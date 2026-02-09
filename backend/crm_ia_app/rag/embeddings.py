from __future__ import annotations

import os
from typing import Optional

import requests


def _api_key() -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for embeddings.")
    return api_key


def _base_url() -> str:
    return os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")


def _model() -> str:
    return os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")


def _normalize_model(model_name: str) -> str:
    return model_name if model_name.startswith("models/") else f"models/{model_name}"


def generate_embedding(text: str) -> Optional[list[float]]:
    url = f"{_base_url().rstrip('/')}/models/{_model()}:embedContent"
    headers = {
        "x-goog-api-key": _api_key(),
        "Content-Type": "application/json",
    }
    payload = {
        "model": _normalize_model(_model()),
        "content": {"parts": [{"text": text}]},
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        embedding = data.get("embedding") or {}
        values = embedding.get("values")
        return values if isinstance(values, list) else None
    except Exception:
        return None
