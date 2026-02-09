from __future__ import annotations

import json
import os
from typing import Any, Optional

try:
    import redis
except ImportError:  # pragma: no cover - optional dependency
    redis = None


def _redis_enabled() -> bool:
    return os.environ.get("REDIS_ENABLED", "").lower() in {"1", "true", "yes", "on"}


def _redis_url() -> str:
    return os.environ.get("REDIS_URL", "redis://localhost:6379/0")


def get_redis_client() -> Optional["redis.Redis"]:
    if redis is None or not _redis_enabled():
        return None
    return redis.Redis.from_url(_redis_url(), decode_responses=True)


def set_json(key: str, value: Any, *, ttl_seconds: int = 3600) -> bool:
    client = get_redis_client()
    if client is None:
        return False
    client.set(key, json.dumps(value), ex=ttl_seconds)
    return True


def get_json(key: str) -> Optional[Any]:
    client = get_redis_client()
    if client is None:
        return None
    raw = client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def append_json_list(key: str, value: Any, *, max_items: int = 20, ttl_seconds: int = 3600) -> bool:
    client = get_redis_client()
    if client is None:
        return False
    try:
        raw = client.get(key)
        items = json.loads(raw) if raw else []
        if not isinstance(items, list):
            items = []
        items.append(value)
        if max_items > 0 and len(items) > max_items:
            items = items[-max_items:]
        client.set(key, json.dumps(items), ex=ttl_seconds)
        return True
    except Exception:
        return False


def acquire_lock(key: str, *, ttl_seconds: int = 300) -> bool:
    client = get_redis_client()
    if client is None:
        return False
    return bool(client.set(key, "1", ex=ttl_seconds, nx=True))
