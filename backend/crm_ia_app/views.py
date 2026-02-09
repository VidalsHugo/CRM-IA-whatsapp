import json
import logging
from typing import Any, Dict, Optional

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.db import IntegrityError

from .chatbot.graph import run_bot
from .chatbot.state import BotState
from .chatbot.workflows import get_available_slots
from .core.redis_client import acquire_lock, append_json_list, get_json, set_json
from .core.redis_keys import conversation_messages_key, conversation_state_key
from .models import Conversation, Customer, Message
from .integrations.whatsapp_waha import resolve_lid

logger = logging.getLogger(__name__)
from .tasks import send_whatsapp_message_task


def _extract_phone(payload: Dict[str, Any]) -> Optional[str]:
    waha_payload = payload.get("payload") or {}
    phone = (
        payload.get("phone")
        or payload.get("from")
        or payload.get("sender", {}).get("phone")
        or payload.get("data", {}).get("from")
        or payload.get("data", {}).get("sender")
        or waha_payload.get("from")
    )
    if not phone:
        return None
    return str(phone).replace("@c.us", "").replace("@s.whatsapp.net", "")


def _is_ignored_sender(raw_phone: str) -> bool:
    lowered = raw_phone.lower()
    return (
        "status@broadcast" in lowered
        or lowered.endswith("@broadcast")
    )


def _extract_message(payload: Dict[str, Any]) -> str:
    waha_payload = payload.get("payload") or {}
    return (
        payload.get("message")
        or payload.get("text")
        or payload.get("body")
        or payload.get("data", {}).get("message")
        or payload.get("data", {}).get("text")
        or waha_payload.get("body")
        or ""
    )


def _extract_name(payload: Dict[str, Any]) -> str:
    return payload.get("name") or payload.get("sender", {}).get("name") or ""


def _serialize_message(message: Message) -> Dict[str, Any]:
    return {
        "id": message.id,
        "direction": message.direction,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }


def _serialize_conversation(
    conversation: Conversation, *, include_messages: bool = False
) -> Dict[str, Any]:
    data = {
        "id": conversation.id,
        "customer_id": conversation.customer_id,
        "status": conversation.status,
        "started_at": conversation.started_at.isoformat(),
        "last_message_at": conversation.last_message_at.isoformat()
        if conversation.last_message_at
        else None,
        "updated_at": conversation.updated_at.isoformat(),
    }
    if include_messages:
        messages = conversation.messages.order_by("created_at")
        data["messages"] = [_serialize_message(message) for message in messages]
    return data


@csrf_exempt
def whatsapp_webhook(request):
    logger.info("webhook.received method=%s", request.method)
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        logger.warning("webhook.invalid_json")
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    logger.info("webhook.payload_keys=%s", list(payload.keys()))

    if payload.get("event") and payload.get("event") != "message":
        logger.info("webhook.ignored event=%s", payload.get("event"))
        return JsonResponse({"status": "ignored"})

    event_id = payload.get("id") or (payload.get("payload") or {}).get("id")
    if event_id:
        dedupe_key = f"webhook:event:{event_id}"
        if not acquire_lock(dedupe_key, ttl_seconds=300):
            logger.info("webhook.duplicate event_id=%s", event_id)
            return JsonResponse({"status": "ignored"})

    if (payload.get("payload") or {}).get("fromMe") is True:
        logger.info("webhook.ignored fromMe=true")
        return JsonResponse({"status": "ignored"})

    raw_phone = (
        payload.get("payload", {}).get("from")
        or payload.get("from")
        or payload.get("data", {}).get("from")
        or ""
    )
    if raw_phone and _is_ignored_sender(str(raw_phone)):
        logger.info("webhook.ignored sender=%s", raw_phone)
        return JsonResponse({"status": "ignored"})

    if raw_phone and str(raw_phone).lower().endswith("@lid"):
        lid = str(raw_phone).split("@", 1)[0]
        resolved = resolve_lid(lid)
        if resolved:
            logger.info("webhook.lid_resolved lid=%s phone=%s", lid, resolved)
            payload["payload"] = payload.get("payload") or {}
            payload["payload"]["from"] = resolved
        else:
            logger.warning("webhook.lid_unresolved lid=%s", lid)
            return JsonResponse({"status": "ignored"})

    phone = _extract_phone(payload)
    if not phone:
        logger.warning("webhook.missing_phone")
        return JsonResponse({"detail": "Missing phone"}, status=400)

    message_text = _extract_message(payload)
    name = _extract_name(payload)
    logger.info("webhook.inbound phone=%s has_message=%s", phone, bool(message_text))

    try:
        customer, created = Customer.objects.get_or_create(
            phone=phone, defaults={"name": name} if name else {}
        )
    except IntegrityError:
        customer = Customer.objects.get(phone=phone)
        created = False
    if not created and name and customer.name != name:
        customer.name = name
        customer.save(update_fields=["name", "updated_at"])

    conversation = (
        Conversation.objects.filter(customer=customer, status=Conversation.Status.OPEN)
        .order_by("-updated_at")
        .first()
    )
    if conversation is None:
        conversation = Conversation.objects.create(customer=customer)

    message = Message.objects.create(
        conversation=conversation,
        customer=customer,
        direction=Message.Direction.INBOUND,
        content=message_text,
        raw_payload=payload,
    )
    append_json_list(
        conversation_messages_key(conversation.id),
        {"role": "user", "content": message_text},
        max_items=20,
        ttl_seconds=3600,
    )

    history_items = get_json(conversation_messages_key(conversation.id)) or []
    history_text = "\n".join(f"{item.get('role')}: {item.get('content')}" for item in history_items)
    include_intro = len([item for item in history_items if item.get("role") == "assistant"]) == 0
    conversation_state = get_json(conversation_state_key(conversation.id)) or {}
    phase = conversation_state.get("phase") or ("inicio" if include_intro else "continuacao")

    bot_state = BotState(
        phone=customer.phone,
        message=message_text,
        context={
            "customer_id": customer.id,
            "conversation_id": conversation.id,
            "scheduled_at": payload.get("scheduled_at"),
            "history": history_text,
            "include_intro": include_intro,
            "pending_appointment": conversation_state.get("pending_appointment"),
            "phase": phase,
        },
    )
    bot_result = run_bot(bot_state)
    response_text = bot_result.get("response") or ""
    logger.info("webhook.bot_result intent=%s has_response=%s", bot_result.get("intent"), bool(response_text))

    outbound_message = None
    if response_text:
        outbound_message = Message.objects.create(
            conversation=conversation,
            customer=customer,
            direction=Message.Direction.OUTBOUND,
            content=response_text,
            raw_payload={"source": "bot", "intent": bot_result.get("intent")},
        )
        append_json_list(
            conversation_messages_key(conversation.id),
            {"role": "assistant", "content": response_text},
            max_items=20,
            ttl_seconds=3600,
        )
        send_whatsapp_message_task.delay(customer.phone, response_text)
        logger.info("webhook.response_queued phone=%s", customer.phone)
    else:
        logger.warning("webhook.empty_response phone=%s", customer.phone)

    conversation.last_message_at = timezone.now()
    conversation.save(update_fields=["last_message_at", "updated_at"])

    set_json(
        conversation_state_key(conversation.id),
        {
            "conversation_id": conversation.id,
            "customer_id": customer.id,
            "phone": customer.phone,
            "last_message_at": conversation.last_message_at.isoformat(),
            "last_message_id": message.id,
            "last_bot_message_id": outbound_message.id if outbound_message else None,
            "intent": bot_result.get("intent"),
            "pending_appointment": (bot_state.context or {}).get("pending_appointment"),
            "phase": "continuacao",
        },
        ttl_seconds=3600,
    )

    return JsonResponse({"status": "ok"})


@csrf_exempt
def chat_process(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    phone = _extract_phone(payload)
    if not phone:
        return JsonResponse({"detail": "Missing phone"}, status=400)

    message_text = _extract_message(payload)
    if not message_text:
        return JsonResponse({"detail": "Missing message"}, status=400)

    name = _extract_name(payload)
    customer, created = Customer.objects.get_or_create(
        phone=phone, defaults={"name": name} if name else {}
    )
    if not created and name and customer.name != name:
        customer.name = name
        customer.save(update_fields=["name", "updated_at"])

    conversation_id = payload.get("conversation_id")
    conversation = None
    if conversation_id:
        conversation = Conversation.objects.filter(
            id=conversation_id, customer=customer
        ).first()
        if conversation is None:
            return JsonResponse({"detail": "Conversation not found"}, status=404)

    if conversation is None:
        conversation = (
            Conversation.objects.filter(customer=customer, status=Conversation.Status.OPEN)
            .order_by("-updated_at")
            .first()
        )
    if conversation is None:
        conversation = Conversation.objects.create(customer=customer)

    message = Message.objects.create(
        conversation=conversation,
        customer=customer,
        direction=Message.Direction.INBOUND,
        content=message_text,
        raw_payload=payload,
    )
    append_json_list(
        conversation_messages_key(conversation.id),
        {"role": "user", "content": message_text},
        max_items=20,
        ttl_seconds=3600,
    )

    history_items = get_json(conversation_messages_key(conversation.id)) or []
    history_text = "\n".join(f"{item.get('role')}: {item.get('content')}" for item in history_items)
    include_intro = len([item for item in history_items if item.get("role") == "assistant"]) == 0
    conversation_state = get_json(conversation_state_key(conversation.id)) or {}
    phase = conversation_state.get("phase") or ("inicio" if include_intro else "continuacao")

    bot_state = BotState(
        phone=customer.phone,
        message=message_text,
        context={
            "customer_id": customer.id,
            "conversation_id": conversation.id,
            "scheduled_at": payload.get("scheduled_at"),
            "history": history_text,
            "include_intro": include_intro,
            "pending_appointment": conversation_state.get("pending_appointment"),
            "phase": phase,
        },
    )
    bot_result = run_bot(bot_state)
    response_text = bot_result.get("response") or ""

    outbound_message = None
    if response_text:
        outbound_message = Message.objects.create(
            conversation=conversation,
            customer=customer,
            direction=Message.Direction.OUTBOUND,
            content=response_text,
            raw_payload={"source": "bot", "intent": bot_result.get("intent")},
        )
        append_json_list(
            conversation_messages_key(conversation.id),
            {"role": "assistant", "content": response_text},
            max_items=20,
            ttl_seconds=3600,
        )
        send_whatsapp_message_task.delay(customer.phone, response_text)
        logger.info("webhook.response_queued phone=%s", customer.phone)

    conversation.last_message_at = timezone.now()
    conversation.save(update_fields=["last_message_at", "updated_at"])

    set_json(
        conversation_state_key(conversation.id),
        {
            "conversation_id": conversation.id,
            "customer_id": customer.id,
            "phone": customer.phone,
            "last_message_at": conversation.last_message_at.isoformat(),
            "last_message_id": message.id,
            "last_bot_message_id": outbound_message.id if outbound_message else None,
            "intent": bot_result.get("intent"),
            "pending_appointment": (bot_state.context or {}).get("pending_appointment"),
            "phase": "continuacao",
        },
        ttl_seconds=3600,
    )

    return JsonResponse(
        {
            "status": "ok",
            "conversation": _serialize_conversation(conversation),
            "message": _serialize_message(message),
            "bot_response": response_text,
            "intent": bot_result.get("intent"),
            "ticket_id": bot_result.get("ticket_id"),
            "appointment_id": bot_result.get("appointment_id"),
        }
    )


def conversation_detail(request, conversation_id: int):
    if request.method != "GET":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    conversation = Conversation.objects.filter(id=conversation_id).first()
    if conversation is None:
        return JsonResponse({"detail": "Conversation not found"}, status=404)

    return JsonResponse(
        _serialize_conversation(conversation, include_messages=True)
    )


def available_appointments(request):
    if request.method != "GET":
        return JsonResponse({"detail": "Method not allowed"}, status=405)

    date_value = request.GET.get("date")
    if not date_value:
        return JsonResponse({"detail": "Missing date"}, status=400)

    try:
        parsed = timezone.datetime.fromisoformat(date_value)
    except ValueError:
        return JsonResponse({"detail": "Invalid date"}, status=400)

    slots = get_available_slots(parsed)
    return JsonResponse({"date": parsed.date().isoformat(), "slots": slots})
