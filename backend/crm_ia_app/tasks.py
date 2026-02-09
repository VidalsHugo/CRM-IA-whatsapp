from __future__ import annotations

from celery import shared_task

from .integrations.whatsapp_waha import send_message


@shared_task
def send_whatsapp_message_task(phone: str, text: str) -> bool:
    return send_message(phone, text)
