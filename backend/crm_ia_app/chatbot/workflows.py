from __future__ import annotations

from calendar import monthrange
from datetime import datetime, time, timedelta
from typing import Optional
import re
import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from .llm import classify_confirmation_llm, parse_datetime_llm
from .state import BotState
from ..core.redis_client import acquire_lock
from ..core.redis_keys import appointment_lock_key
from ..models import Appointment, Conversation, Customer, Ticket

logger = logging.getLogger(__name__)


def get_available_slots(
    date_value: datetime,
    *,
    start_time: time = time(8, 0),
    end_time: time = time(18, 0),
    slot_minutes: int = 30,
) -> list[str]:
    day_start = datetime.combine(date_value.date(), start_time)
    day_end = datetime.combine(date_value.date(), end_time)
    if timezone.is_naive(day_start):
        day_start = timezone.make_aware(day_start, timezone.get_current_timezone())
    if timezone.is_naive(day_end):
        day_end = timezone.make_aware(day_end, timezone.get_current_timezone())

    existing = Appointment.objects.filter(
        scheduled_at__gte=day_start,
        scheduled_at__lt=day_end,
    ).exclude(status=Appointment.Status.CANCELLED)
    booked = {appt.scheduled_at for appt in existing}

    slots = []
    cursor = day_start
    while cursor < day_end:
        if cursor not in booked:
            slots.append(cursor.strftime("%Y-%m-%d %H:%M"))
        cursor += timedelta(minutes=slot_minutes)
    return slots


def get_day_slot_status(
    date_value: datetime,
    *,
    start_time: time = time(8, 0),
    end_time: time = time(18, 0),
    slot_minutes: int = 30,
) -> list[tuple[str, str]]:
    day_start = datetime.combine(date_value.date(), start_time)
    day_end = datetime.combine(date_value.date(), end_time)
    if timezone.is_naive(day_start):
        day_start = timezone.make_aware(day_start, timezone.get_current_timezone())
    if timezone.is_naive(day_end):
        day_end = timezone.make_aware(day_end, timezone.get_current_timezone())

    existing = Appointment.objects.filter(
        scheduled_at__gte=day_start,
        scheduled_at__lt=day_end,
    ).exclude(status=Appointment.Status.CANCELLED)
    booked = {appt.scheduled_at for appt in existing}

    slots = []
    cursor = day_start
    while cursor < day_end:
        status = "ocupado" if cursor in booked else "livre"
        slots.append((cursor.strftime("%H:%M"), status))
        cursor += timedelta(minutes=slot_minutes)
    return slots


def _availability_window_from_message(message: str) -> tuple[datetime, datetime, str]:
    text = (message or "").lower()
    now = timezone.now()

    parsed, _ = _parse_datetime_with_time(message)
    base_date = parsed or now
    if timezone.is_naive(base_date):
        base_date = timezone.make_aware(base_date, timezone.get_current_timezone())

    if "mes" in text or "mês" in text:
        year = base_date.year
        month = base_date.month
        last_day = monthrange(year, month)[1]
        start = datetime(year, month, 1)
        end = datetime(year, month, last_day, 23, 59)
        if timezone.is_naive(start):
            start = timezone.make_aware(start, timezone.get_current_timezone())
        if timezone.is_naive(end):
            end = timezone.make_aware(end, timezone.get_current_timezone())
        return start, end, "mes"

    if "semana" in text:
        weekday = base_date.weekday()
        start_date = (base_date - timedelta(days=weekday)).date()
        end_date = start_date + timedelta(days=6)
        start = datetime.combine(start_date, time(0, 0))
        end = datetime.combine(end_date, time(23, 59))
        if timezone.is_naive(start):
            start = timezone.make_aware(start, timezone.get_current_timezone())
        if timezone.is_naive(end):
            end = timezone.make_aware(end, timezone.get_current_timezone())
        return start, end, "semana"

    if parsed:
        start = datetime.combine(base_date.date(), time(0, 0))
        end = datetime.combine(base_date.date(), time(23, 59))
        if timezone.is_naive(start):
            start = timezone.make_aware(start, timezone.get_current_timezone())
        if timezone.is_naive(end):
            end = timezone.make_aware(end, timezone.get_current_timezone())
        return start, end, "dia"

    start = datetime.combine(now.date(), time(0, 0))
    end = datetime.combine((now + timedelta(days=2)).date(), time(23, 59))
    if timezone.is_naive(start):
        start = timezone.make_aware(start, timezone.get_current_timezone())
    if timezone.is_naive(end):
        end = timezone.make_aware(end, timezone.get_current_timezone())
    return start, end, "proximos_3_dias"


def get_availability_summary(message: str) -> str:
    start, end, window = _availability_window_from_message(message)
    day_cursor = start.date()
    day_end = end.date()
    lines: list[str] = []
    while day_cursor <= day_end:
        day_dt = datetime.combine(day_cursor, time(0, 0))
        if timezone.is_naive(day_dt):
            day_dt = timezone.make_aware(day_dt, timezone.get_current_timezone())
        slots = get_day_slot_status(day_dt)
        if not slots:
            lines.append(f"{day_cursor.isoformat()}: sem horarios configurados.")
        else:
            preview = ", ".join(f"{slot} {status}" for slot, status in slots)
            lines.append(f"{day_cursor.isoformat()}: {preview}")
        day_cursor += timedelta(days=1)
    header = f"Disponibilidade ({window}):"
    return header + "\n" + "\n".join(lines)


def _parse_datetime(value: str) -> Optional[datetime]:
    if not value:
        return None
    value = value.strip()
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        pass
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _parse_datetime_with_time(value: str) -> tuple[Optional[datetime], bool]:
    explicit = _extract_explicit_datetime(value)
    if explicit:
        parsed, has_time = explicit
        return _normalize_datetime_from_message(value, parsed), has_time
    parsed = _parse_datetime(value)
    if parsed:
        has_time = ":" in value
        return _normalize_datetime_from_message(value, parsed), has_time
    llm_value = parse_datetime_llm(value)
    if not llm_value:
        return None, False
    parsed = _parse_datetime(llm_value)
    if not parsed:
        return None, False
    has_time = ":" in llm_value
    return _normalize_datetime_from_message(value, parsed), has_time


def _normalize_datetime_from_message(message: str, parsed: datetime) -> datetime:
    text = (message or "").lower()
    now = timezone.now()
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())

    year_explicit = bool(re.search(r"\b20\d{2}\b", text))

    month_names = [
        "janeiro",
        "fevereiro",
        "marco",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ]
    month_explicit = any(name in text for name in month_names)
    if not month_explicit:
        if re.search(r"\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b", text):
            month_explicit = True

    year = parsed.year if year_explicit else now.year
    month = parsed.month if month_explicit else now.month
    day = parsed.day

    last_day = monthrange(year, month)[1]
    if day > last_day:
        day = last_day

    normalized = parsed.replace(year=year, month=month, day=day)
    return normalized


def _message_has_date(message: str) -> bool:
    text = (message or "").lower()
    if re.search(r"\b20\d{2}\b", text):
        return True
    if re.search(r"\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b", text):
        return True
    month_names = [
        "janeiro",
        "fevereiro",
        "marco",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ]
    return any(name in text for name in month_names)


def _extract_explicit_datetime(message: str) -> Optional[tuple[datetime, bool]]:
    text = (message or "").lower()
    now = timezone.now()

    day = None
    month = None
    year = None

    match = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", text)
    if match:
        day = int(match.group(1))
        month = int(match.group(2))
        if match.group(3):
            year = int(match.group(3))
            if year < 100:
                year += 2000

    if day is None:
        match = re.search(r"\bdia\s+(\d{1,2})\b", text)
        if match:
            day = int(match.group(1))

    month_names = {
        "janeiro": 1,
        "fevereiro": 2,
        "marco": 3,
        "abril": 4,
        "maio": 5,
        "junho": 6,
        "julho": 7,
        "agosto": 8,
        "setembro": 9,
        "outubro": 10,
        "novembro": 11,
        "dezembro": 12,
    }
    for name, number in month_names.items():
        if name in text:
            month = number
            break

    if day is None:
        return None

    if month is None:
        month = now.month
    if year is None:
        year = now.year

    hour = 0
    minute = 0
    has_time = False

    match = re.search(r"\b(\d{1,2})[:h](\d{2})\b", text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2))
        has_time = True
    else:
        match = re.search(r"\bas\s+(\d{1,2})(?:[:h](\d{2}))?\b", text)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2) or 0)
            has_time = True
        else:
            match = re.search(r"\b(\d{1,2})\s*h\b", text)
            if match:
                hour = int(match.group(1))
                minute = 0
                has_time = True

    try:
        parsed = datetime(year, month, day, hour, minute)
    except ValueError:
        return None

    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed, has_time


def _priority_from_message(message: str) -> str:
    text = (message or "").lower()
    if any(word in text for word in ["urgente", "urgent", "imediato", "critico", "critico"]):
        return Ticket.Priority.URGENT
    if any(word in text for word in ["alto", "alta", "grave"]):
        return Ticket.Priority.HIGH
    if any(word in text for word in ["medio", "medio", "normal"]):
        return Ticket.Priority.MEDIUM
    return Ticket.Priority.LOW


def create_ticket(state: BotState) -> BotState:
    customer_id = state.context.get("customer_id")
    conversation_id = state.context.get("conversation_id")
    if not customer_id:
        state.response = "Nao consegui identificar o cliente para abrir o ticket."
        return state

    customer = Customer.objects.get(id=customer_id)
    conversation = (
        Conversation.objects.filter(id=conversation_id).first() if conversation_id else None
    )

    ticket = Ticket.objects.create(
        customer=customer,
        conversation=conversation,
        title="Suporte via WhatsApp",
        description=state.message,
        priority=_priority_from_message(state.message),
    )
    state.ticket_id = ticket.id
    state.response = f"Seu ticket foi aberto com sucesso. Numero: {ticket.id}."
    return state


def schedule_appointment(state: BotState) -> BotState:
    customer_id = state.context.get("customer_id")
    conversation_id = state.context.get("conversation_id")
    raw_datetime = state.context.get("scheduled_at") or state.message
    pending = state.context.get("pending_appointment")

    text_lower = (state.message or "").lower()

    use_pending = False
    scheduled_at = None
    has_time = False

    if pending:
        if _message_has_date(state.message):
            logger.info("scheduling.pending_overridden new_message=%s pending=%s", state.message, pending)
            state.context["pending_appointment"] = None
            pending = None
        else:
            logger.info("scheduling.pending_detected pending=%s", pending)
    if pending:
        scheduled_at = _parse_datetime(str(pending))
        if scheduled_at is None:
            state.context["pending_appointment"] = None
            state.context["appointment_context"] = (
                "Nao consegui manter o horario pendente. Peca a data novamente."
            )
            return state

        decision = classify_confirmation_llm(state.message)
        logger.info("scheduling.confirmation_decision decision=%s message=%s", decision, state.message)
        if decision == "NO":
            state.context["pending_appointment"] = None
            state.context["appointment_context"] = (
                "Sem problemas. Pergunte uma nova data e horario."
            )
            return state

        if decision != "YES":
            state.context["appointment_context"] = (
                f"Confirme o agendamento para {scheduled_at.strftime('%Y-%m-%d %H:%M')} com 'sim' ou indique outro horario."
            )
            return state
        use_pending = True

    if not use_pending:
        scheduled_at, has_time = _parse_datetime_with_time(str(raw_datetime))
    else:
        has_time = True
    if scheduled_at is None:
        if any(
            kw in text_lower
            for kw in ["dias disponiveis", "horarios disponiveis", "disponiveis", "disponivel", "livre"]
        ):
            state.context["appointment_context"] = get_availability_summary(state.message)
        else:
            state.context["appointment_context"] = (
                "Nao consegui identificar a data. Pergunte a data desejada."
            )
        return state

    logger.info(
        "scheduling.parsed scheduled_at=%s has_time=%s message=%s",
        scheduled_at,
        has_time,
        state.message,
    )

    if timezone.is_naive(scheduled_at):
        scheduled_at = timezone.make_aware(scheduled_at, timezone.get_current_timezone())

    if not has_time:
        slots = get_available_slots(scheduled_at)
        if not slots:
            state.context["appointment_context"] = (
                "Nao ha horarios disponiveis para essa data. Sugira outro dia."
            )
        else:
            status_list = get_day_slot_status(scheduled_at)
            preview = ", ".join(f"{slot} {status}" for slot, status in status_list)
            state.context["appointment_context"] = (
                f"Horarios em {scheduled_at.date().isoformat()}: {preview}. "
                "Solicite ao paciente escolher um horario."
            )
        return state

    if not pending:
        state.context["pending_appointment"] = scheduled_at.isoformat()
        state.context["appointment_context"] = (
            f"Confirme o agendamento para {scheduled_at.strftime('%Y-%m-%d %H:%M')}."
        )
        return state

    lock_key = appointment_lock_key(scheduled_at)
    if not acquire_lock(lock_key, ttl_seconds=300):
        state.context["appointment_context"] = "Horario acabou de ser reservado. Peca outro horario."
        return state

    conflict = Appointment.objects.filter(scheduled_at=scheduled_at).exclude(
        status=Appointment.Status.CANCELLED
    )
    if conflict.exists():
        state.context["appointment_context"] = "Horario indisponivel. Peca outro horario."
        return state

    if not customer_id:
        state.response = "Nao consegui identificar o cliente para agendar."
        return state

    customer = Customer.objects.get(id=customer_id)
    conversation = (
        Conversation.objects.filter(id=conversation_id).first() if conversation_id else None
    )

    try:
        with transaction.atomic():
            appointment = Appointment.objects.create(
                customer=customer,
                conversation=conversation,
                scheduled_at=scheduled_at,
                status=Appointment.Status.CONFIRMED,
                notes=state.message,
            )
    except IntegrityError:
        state.context["appointment_context"] = "Horario indisponivel. Peca outro horario."
        return state

    state.appointment_id = appointment.id
    state.context["appointment_context"] = (
        f"Agendamento confirmado para {scheduled_at.isoformat()}."
    )
    state.context["pending_appointment"] = None
    return state
