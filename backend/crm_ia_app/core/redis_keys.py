from __future__ import annotations

from datetime import datetime


def conversation_state_key(conversation_id: int) -> str:
    return f"conversation:{conversation_id}"


def conversation_messages_key(conversation_id: int) -> str:
    return f"conversation:{conversation_id}:messages"


def rate_limit_key(phone: str) -> str:
    return f"rate:{phone}"


def appointment_lock_key(scheduled_at: datetime | str) -> str:
    value = scheduled_at.isoformat() if isinstance(scheduled_at, datetime) else str(scheduled_at)
    return f"lock:appointment:{value}"
