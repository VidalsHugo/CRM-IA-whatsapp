from __future__ import annotations

from typing import Any, Dict
import logging

from .intents import classify_intent_basic
from .llm import classify_intent_llm, generate_response_llm
from .workflows import schedule_appointment
from ..rag.search import search_knowledge_base
from .state import BotState

try:
    from langgraph.graph import END, StateGraph
except ImportError:  # pragma: no cover - optional dependency
    StateGraph = None
    END = "END"

logger = logging.getLogger(__name__)

def _build_graph() -> "StateGraph | None":
    if StateGraph is None:
        return None

    graph = StateGraph(BotState)

    def classify(state: BotState) -> BotState:
        state.intent = classify_intent_llm(state.message)
        logger.info("agent.route intent=%s phone=%s", state.intent, state.phone)
        return state

    def medical_rag(state: BotState) -> BotState:
        if state.intent == "MEDICAL_INFO":
            logger.info("agent.medical_rag phone=%s", state.phone)
            state.rag_context = search_knowledge_base(state.message, top_k=3)
        return state

    def finance_rag(state: BotState) -> BotState:
        if state.intent == "FINANCE":
            logger.info("agent.finance_rag phone=%s", state.phone)
            state.rag_context = search_knowledge_base(state.message, top_k=3)
        return state

    def schedule_flow(state: BotState) -> BotState:
        logger.info("agent.scheduling_flow phone=%s", state.phone)
        return schedule_appointment(state)

    def respond(state: BotState) -> BotState:
        if state.response:
            state.context["response"] = state.response
            return state

        # Close loop: if user says no after a closing question, end politely.
        history_text = (
            state.context.get("history") if isinstance(state.context, dict) else ""
        ) or ""
        message_text = (state.message or "").strip().lower()
        if (
            "posso te ajudar com algo a mais" in history_text.lower()
            and ("nao" in message_text or "não" in message_text or "n" == message_text)
        ):
            response = "Ok, tenha um bom dia/boa tarde/boa noite."
            state.response = response
            state.context["response"] = response
            return state

        context_text = ""
        if state.rag_context:
            context_text = "\n\n".join(
                f"{doc['title']}: {doc['content']}" for doc in state.rag_context
            )
        response = generate_response_llm(
            state.message,
            intent=state.intent or "FALLBACK",
            context=context_text or None,
            conversation_history=(
                state.context.get("history") if isinstance(state.context, dict) else None
            ),
            include_intro=bool(state.context.get("include_intro")) if isinstance(state.context, dict) else False,
            appointment_context=(state.context.get("appointment_context") if isinstance(state.context, dict) else None),
            agent_key=state.intent,
            conversation_phase=(
                state.context.get("phase") if isinstance(state.context, dict) else None
            ),
        )
        appointment_id = getattr(state, "appointment_id", None)
        appointment_context = (
            state.context.get("appointment_context") if isinstance(state.context, dict) else ""
        ) or ""
        if appointment_id and "agendamento confirmado" in appointment_context.lower():
            if "agendamento confirmado" not in (response or "").lower():
                response = f"{appointment_context} Posso te ajudar com algo a mais?"
        logger.info("agent.respond intent=%s has_response=%s phone=%s", state.intent, bool(response), state.phone)
        if not response:
            response = generate_response_llm(
                state.message,
                intent="FALLBACK",
                context=None,
                conversation_history=(state.context.get("history") if isinstance(state.context, dict) else None),
                include_intro=bool(state.context.get("include_intro")) if isinstance(state.context, dict) else False,
                agent_key="RECEPTION",
                conversation_phase=(
                    state.context.get("phase") if isinstance(state.context, dict) else None
                ),
            )
            logger.info("agent.respond_fallback has_response=%s phone=%s", bool(response), state.phone)
        state.response = response
        state.context["response"] = response
        return state

    graph.add_node("classify_intent", classify)
    graph.add_node("medical_rag", medical_rag)
    graph.add_node("finance_rag", finance_rag)
    graph.add_node("schedule", schedule_flow)
    graph.add_node("final_response", respond)
    graph.set_entry_point("classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        lambda state: state.intent or "FALLBACK",
        {
            "RECEPTION": "final_response",
            "SCHEDULING": "schedule",
            "MEDICAL_INFO": "medical_rag",
            "FINANCE": "finance_rag",
            "HUMANO": "final_response",
            "FALLBACK": "final_response",
        },
    )
    graph.add_edge("medical_rag", "final_response")
    graph.add_edge("finance_rag", "final_response")
    graph.add_edge("schedule", "final_response")
    graph.add_edge("final_response", END)

    return graph.compile()


_GRAPH = _build_graph()


def run_bot(state: BotState) -> Dict[str, Any]:
    if _GRAPH is None:
        intent = classify_intent_llm(state.message)
        rag_context = (
            search_knowledge_base(state.message, top_k=3)
            if intent in {"MEDICAL_INFO", "FINANCE"}
            else []
        )
        if intent == "SCHEDULING":
            state.intent = intent
            state.rag_context = rag_context
            state = schedule_appointment(state)
        context_text = ""
        if rag_context:
            context_text = "\n\n".join(
                f"{doc['title']}: {doc['content']}" for doc in rag_context
            )
        response = state.response or generate_response_llm(
            state.message,
            intent=intent,
            context=context_text or None,
            conversation_history=(state.context.get("history") if isinstance(state.context, dict) else None),
            include_intro=bool(state.context.get("include_intro")) if isinstance(state.context, dict) else False,
            appointment_context=(state.context.get("appointment_context") if isinstance(state.context, dict) else None),
            agent_key=intent,
            conversation_phase=(
                state.context.get("phase") if isinstance(state.context, dict) else None
            ),
        )
        if not response:
            response = generate_response_llm(
                state.message,
                intent="FALLBACK",
                context=None,
                conversation_history=(state.context.get("history") if isinstance(state.context, dict) else None),
                include_intro=bool(state.context.get("include_intro")) if isinstance(state.context, dict) else False,
                agent_key="RECEPTION",
                conversation_phase=(
                    state.context.get("phase") if isinstance(state.context, dict) else None
                ),
            )
        return {
            "intent": intent,
            "response": response,
            "rag_context": rag_context,
            "ticket_id": state.ticket_id,
            "appointment_id": state.appointment_id,
        }

    result = _GRAPH.invoke(state)

    def _get(attr: str, default: Any = None) -> Any:
        if hasattr(result, attr):
            return getattr(result, attr)
        if isinstance(result, dict):
            return result.get(attr, default)
        return default

    return {
        "intent": _get("intent"),
        "response": (_get("context") or {}).get("response"),
        "rag_context": _get("rag_context"),
        "ticket_id": _get("ticket_id"),
        "appointment_id": _get("appointment_id"),
    }
