from __future__ import annotations

import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional

import requests

from .intents import classify_intent_basic
from .agent import get_agent_profile


INTENT_OPTIONS = ["RECEPTION", "SCHEDULING", "MEDICAL_INFO", "FINANCE", "HUMANO", "FALLBACK"]
logger = logging.getLogger(__name__)


def _api_key() -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for LLM usage.")
    return api_key


def _base_url() -> str:
    return os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")


def _model() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def _provider() -> str:
    return os.environ.get("LLM_PROVIDER", "gemini").lower().strip()


def _now_brasilia() -> str:
    try:
        now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    except Exception:
        now = datetime.utcnow()
    return now.strftime("%Y-%m-%d %H:%M")


def _grok_base_url() -> str:
    return os.environ.get("GROK_BASE_URL", "https://api.x.ai/v1")


def _grok_model() -> str:
    return os.environ.get("GROK_MODEL", "grok-4-fast-non-reasoning")


def _grok_api_key() -> str:
    api_key = os.environ.get("GROK_API_KEY")
    if not api_key:
        raise RuntimeError("GROK_API_KEY is required for GROK usage.")
    return api_key


def _groq_base_url() -> str:
    return os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1")


def _groq_model() -> str:
    return os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")


def _groq_api_key() -> str:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is required for GROQ usage.")
    return api_key


def _post_generate_content(text: str, *, temperature: float, max_tokens: int) -> Optional[str]:
    if _provider() == "grok":
        return _post_generate_content_grok(text, temperature=temperature, max_tokens=max_tokens)
    if _provider() == "groq":
        return _post_generate_content_groq(text, temperature=temperature, max_tokens=max_tokens)
    url = f"{_base_url().rstrip('/')}/models/{_model()}:generateContent"
    headers = {
        "x-goog-api-key": _api_key(),
        "Content-Type": "application/json",
    }
    payload = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        if not resp.ok:
            logger.warning(
                "gemini.generate_failed status=%s model=%s body=%s",
                resp.status_code,
                _model(),
                resp.text[:500],
            )
            return None
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            logger.warning("gemini.empty_candidates model=%s data=%s", _model(), str(data)[:500])
            return None
        first = candidates[0]
        finish_reason = first.get("finishReason")
        parts = (first.get("content") or {}).get("parts") or []
        if not parts:
            logger.warning(
                "gemini.empty_parts model=%s finish=%s safety=%s",
                _model(),
                first.get("finishReason"),
                first.get("safetyRatings"),
            )
            return None
        text_out = " ".join((part.get("text") or "").strip() for part in parts).strip()
        if not text_out:
            logger.warning(
                "gemini.empty_text model=%s finish=%s safety=%s",
                _model(),
                finish_reason,
                first.get("safetyRatings"),
            )
            return None
        if finish_reason and finish_reason != "STOP":
            logger.warning(
                "gemini.finish_reason model=%s finish=%s text_len=%s",
                _model(),
                finish_reason,
                len(text_out),
            )
        return text_out
    except Exception:
        logger.exception("gemini.request_exception model=%s", _model())
        return None


def _post_generate_content_grok(
    text: str, *, temperature: float, max_tokens: int
) -> Optional[str]:
    url = f"{_grok_base_url().rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {_grok_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": _grok_model(),
        "messages": [{"role": "user", "content": text}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        if not resp.ok:
            logger.warning(
                "grok.generate_failed status=%s model=%s body=%s",
                resp.status_code,
                _grok_model(),
                resp.text[:500],
            )
            return None
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            logger.warning("grok.empty_choices model=%s data=%s", _grok_model(), str(data)[:500])
            return None
        message = choices[0].get("message") or {}
        content = (message.get("content") or "").strip()
        if not content:
            logger.warning("grok.empty_text model=%s", _grok_model())
            return None
        return content
    except Exception:
        logger.exception("grok.request_exception model=%s", _grok_model())
        return None


def _post_generate_content_groq(
    text: str, *, temperature: float, max_tokens: int
) -> Optional[str]:
    url = f"{_groq_base_url().rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {_groq_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": _groq_model(),
        "messages": [{"role": "user", "content": text}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        if not resp.ok:
            logger.warning(
                "groq.generate_failed status=%s model=%s body=%s",
                resp.status_code,
                _groq_model(),
                resp.text[:500],
            )
            return None
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            logger.warning("groq.empty_choices model=%s data=%s", _groq_model(), str(data)[:500])
            return None
        message = choices[0].get("message") or {}
        content = (message.get("content") or "").strip()
        if not content:
            logger.warning("groq.empty_text model=%s", _groq_model())
            return None
        return content
    except Exception:
        logger.exception("groq.request_exception model=%s", _groq_model())
        return None


def parse_datetime_llm(message: str) -> Optional[str]:
    system = (
        "Voce extrai datas e horarios de mensagens em portugues (Brasil). "
        "Responda apenas com uma data/hora normalizada em ISO. "
        "Se houver apenas data, responda YYYY-MM-DD. "
        "Se houver data e hora, responda YYYY-MM-DD HH:MM. "
        "Assuma mes e ano atuais quando o usuario nao especificar, "
        "a menos que ele peça explicitamente outro mes/ano. "
        "Se nao for possivel, responda NONE."
    )
    prompt = f"{system}\nMensagem: {message!r}"
    content = _post_generate_content(prompt, temperature=0, max_tokens=20)
    if not content:
        return None
    value = content.strip()
    return None if value.upper() == "NONE" else value


def classify_intent_llm(message: str) -> str:
    system = (
        "Voce e um classificador de agentes para um CRM via WhatsApp. "
        "Responda apenas com uma das opcoes: RECEPTION, SCHEDULING, MEDICAL_INFO, FINANCE, HUMANO, FALLBACK."
    )
    prompt = f"{system}\nMensagem do cliente: {message!r}"
    content = _post_generate_content(prompt, temperature=0, max_tokens=10)
    if not content:
        return classify_intent_basic(message)
    content = content.strip().upper()
    return content if content in INTENT_OPTIONS else classify_intent_basic(message)


def classify_confirmation_llm(message: str) -> str:
    system = (
        "Classifique a resposta do cliente sobre confirmar um agendamento. "
        "Responda apenas com: YES, NO, ou UNKNOWN.\n"
        "Exemplos YES: 'sim', 'quero sim', 'pode ser', 'confirmo', 'ok'.\n"
        "Exemplos NO: 'nao', 'não', 'nao quero', 'cancelar'.\n"
        "UNKNOWN: respostas neutras ou sem confirmacao."
    )
    prompt = f"{system}\nMensagem: {message!r}"
    content = _post_generate_content(prompt, temperature=0, max_tokens=10)
    if not content:
        return "UNKNOWN"
    value = content.strip().upper()
    return value if value in {"YES", "NO", "UNKNOWN"} else "UNKNOWN"


def generate_response_llm(
    message: str,
    *,
    intent: str,
    context: str | None = None,
    conversation_history: str | None = None,
    include_intro: bool = False,
    appointment_context: str | None = None,
    agent_key: str | None = None,
    conversation_phase: str | None = None,
) -> str:
    agent = get_agent_profile(agent_key or intent)
    system = (
        "Voce e um assistente de atendimento via WhatsApp. "
        "Responda em uma unica mensagem, de forma breve, clara e amigavel. "
        "Se houver contexto, utilize-o. "
        "Se Introducao_Obrigatoria=nao, nao cumprimente nem se apresente."
    )
    parts = [f"Intent: {intent}", f"Mensagem: {message}"]
    if conversation_history:
        parts.append(f"Historico: {conversation_history}")
    if context:
        parts.append(f"Contexto: {context}")
    if appointment_context:
        parts.append(f"ContextoAgendamento: {appointment_context}")
    prompt = (
        f"{system}\n"
        f"Agente: {agent.name}\n"
        f"Descricao: {agent.description}\n"
        f"Instrucoes: {agent.instructions}\n"
        f"Agora_Brasilia: {_now_brasilia()}\n"
        f"Fase_Conversa: {conversation_phase or 'continuacao'}\n"
        f"Introducao_Obrigatoria: {'sim' if include_intro else 'nao'}\n"
        + "\n".join(parts)
    )
    content = _post_generate_content(prompt, temperature=0.4, max_tokens=50400)
    if not content:
        content = _post_generate_content(prompt, temperature=0, max_tokens=50200)
    if not content:
        slim_prompt = (
            "Responda em uma unica mensagem curta e amigavel. "
            f"Mensagem: {message!r}"
        )
        content = _post_generate_content(slim_prompt, temperature=0, max_tokens=80)
    return content or ""
