from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class BotState:
    phone: str
    message: str
    intent: Optional[str] = None
    sentiment: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)
    rag_context: list[dict[str, Any]] = field(default_factory=list)
    response: Optional[str] = None
    ticket_id: Optional[int] = None
    appointment_id: Optional[int] = None
