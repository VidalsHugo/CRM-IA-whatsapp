from __future__ import annotations

import logging
import os
from typing import Optional

import requests


def _enabled() -> bool:
    return os.environ.get("WAHA_ENABLED", "").lower() in {"1", "true", "yes", "on"}


def _base_url() -> str:
    return os.environ.get("WAHA_BASE_URL", "http://localhost:3000")


def _api_key() -> Optional[str]:
    return os.environ.get("WAHA_API_KEY")


def _session() -> str:
    return os.environ.get("WAHA_SESSION", "default")


def _chat_id(phone: str) -> str:
    value = phone.strip()
    if value.endswith("@c.us"):
        return value
    return f"{value}@c.us"


def resolve_lid(lid: str) -> Optional[str]:
    if not lid:
        return None
    api_key = _api_key()
    if not api_key:
        return None
    url = f"{_base_url().rstrip('/')}/api/{_session()}/lids/{lid}"
    headers = {"X-Api-Key": api_key}
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if not resp.ok:
            logging.getLogger(__name__).warning(
                "waha.resolve_lid_failed status=%s body=%s", resp.status_code, resp.text[:200]
            )
            return None
        data = resp.json()
        phone = data.get("phoneNumber") or data.get("phone") or data.get("pn")
        if phone:
            return str(phone)
        return None
    except Exception:
        logging.getLogger(__name__).exception("waha.resolve_lid_exception")
        return None


def send_message(phone: str, text: str) -> bool:
    if not _enabled():
        raise RuntimeError("WAHA_ENABLED must be true to send WhatsApp messages.")

    api_key = _api_key()
    if not api_key:
        raise RuntimeError("WAHA_API_KEY is required to send WhatsApp messages.")

    url = f"{_base_url().rstrip('/')}/api/sendText"
    headers = {"X-Api-Key": api_key}
    payload = {
        "session": _session(),
        "chatId": _chat_id(phone),
        "text": text,
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        if not resp.ok:
            logging.getLogger(__name__).warning(
                "waha.send_failed status=%s body=%s", resp.status_code, resp.text[:200]
            )
        return resp.ok
    except Exception:
        logging.getLogger(__name__).exception("waha.send_exception")
        return False
