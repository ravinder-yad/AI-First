from __future__ import annotations

import json
import re
from datetime import datetime
from functools import lru_cache
from typing import Any, TypedDict

from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph

from app.agent.tools import TOOLS_REGISTRY, serialize_interaction
from app.core.config import get_settings
from app.db.database import SessionLocal


settings = get_settings()


class AgentState(TypedDict, total=False):
    user_message: str
    interaction_id: int | None
    tool_name: str
    tool_payload: dict[str, Any]
    tool_result: dict[str, Any]
    final_message: str
    suggestion: dict[str, Any] | None


def _try_parse_date(text: str) -> str | None:
    match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", text)
    if not match:
        if "today" in text.lower():
            return datetime.now().date().isoformat()
        return None
    day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    year = year if year > 100 else 2000 + year
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _try_parse_time(text: str) -> str | None:
    match_24 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
    if match_24:
        return f"{int(match_24.group(1)):02d}:{match_24.group(2)}"
    match_ampm = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text.lower())
    if not match_ampm:
        return None
    hour = int(match_ampm.group(1))
    minute = int(match_ampm.group(2) or "0")
    period = match_ampm.group(3)
    if period == "pm" and hour < 12:
        hour += 12
    if period == "am" and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute:02d}"


def _extract_hcp_name(text: str) -> str:
    dr_match = re.search(r"\bDr\.?\s+[A-Za-z]+(?:\s+[A-Za-z]+)?", text)
    if dr_match:
        raw_name = dr_match.group(0).strip()
        parts = raw_name.split()
        if parts and parts[-1].lower() in {"today", "yesterday", "tomorrow"}:
            parts = parts[:-1]
        return " ".join(parts)
    met_match = re.search(r"\bmet\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)", text.lower())
    if met_match:
        words = met_match.group(1).split()
        return " ".join(word.capitalize() for word in words)
    return "Unknown HCP"


def _extract_keywords(text: str, words: list[str]) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for word in words:
        if word in lowered:
            found.append(word.title())
    return found


def _heuristic_payload_for_log(message: str) -> dict[str, Any]:
    lowered = message.lower()
    if "email" in lowered:
        interaction_type = "Email"
    elif "call" in lowered or "phone" in lowered:
        interaction_type = "Call"
    else:
        interaction_type = "Meeting"

    sentiment = "neutral"
    if any(token in lowered for token in ["good", "great", "positive", "interested", "promising"]):
        sentiment = "positive"
    if any(token in lowered for token in ["negative", "declined", "not interested", "issue", "concern"]):
        sentiment = "negative"

    products = _extract_keywords(
        message,
        ["paracetamol", "insulin", "metformin", "atorvastatin", "aspirin", "amoxicillin"],
    )
    topics = _extract_keywords(
        message,
        ["safety", "efficacy", "adherence", "pricing", "dosage", "guideline", "availability"],
    )

    return {
        "hcp_name": _extract_hcp_name(message),
        "interaction_type": interaction_type,
        "interaction_date": _try_parse_date(message),
        "interaction_time": _try_parse_time(message),
        "notes": message.strip(),
        "topics": topics,
        "materials": products,
        "samples": products if "sample" in lowered else [],
        "sentiment": sentiment,
        "outcome": "HCP requested follow-up discussion." if "follow" in lowered else "",
        "follow_up_action": "Send follow-up summary and schedule revisit." if "follow" in lowered else "",
        "follow_up_date": _try_parse_date(message) if "follow" in lowered else None,
    }


def _parse_llm_json(raw_text: str) -> dict[str, Any] | None:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _classify_with_llm(message: str, interaction_id: int | None) -> dict[str, Any] | None:
    if not settings.groq_api_key:
        return None

    llm = ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0.1,
    )
    prompt = (
        "You are a CRM agent router. Return ONLY JSON with keys: tool_name and tool_payload.\n"
        "Allowed tool_name values: log_interaction, edit_interaction, get_recent_interactions, "
        "summarize_hcp_history, suggest_followup.\n"
        "If message asks to save/log an interaction, use log_interaction and include structured fields.\n"
        "If message asks to edit/update, use edit_interaction and include interaction_id if available and updates.\n"
        f"interaction_id context: {interaction_id}\n"
        f"user_message: {message}\n"
    )
    response = llm.invoke(prompt)
    parsed = _parse_llm_json(response.content if hasattr(response, "content") else str(response))
    return parsed


def classify_intent_node(state: AgentState) -> AgentState:
    message = state["user_message"]
    interaction_id = state.get("interaction_id")
    llm_decision = _classify_with_llm(message, interaction_id)

    if llm_decision and llm_decision.get("tool_name") in TOOLS_REGISTRY:
        return {
            **state,
            "tool_name": llm_decision["tool_name"],
            "tool_payload": llm_decision.get("tool_payload", {}),
        }

    lowered = message.lower()
    if any(token in lowered for token in ["edit", "update", "change", "modify"]):
        updates: dict[str, Any] = {}
        if "positive" in lowered:
            updates["sentiment"] = "positive"
        elif "negative" in lowered:
            updates["sentiment"] = "negative"
        elif "neutral" in lowered:
            updates["sentiment"] = "neutral"
        if "notes:" in lowered:
            notes_text = message.split(":", 1)[-1].strip()
            updates["notes"] = notes_text
        return {
            **state,
            "tool_name": "edit_interaction",
            "tool_payload": {"interaction_id": interaction_id, "updates": updates},
        }

    if any(token in lowered for token in ["recent", "latest", "last interactions", "show interactions"]):
        return {**state, "tool_name": "get_recent_interactions", "tool_payload": {"limit": 8}}

    if any(token in lowered for token in ["history", "summary for", "hcp summary"]):
        return {
            **state,
            "tool_name": "summarize_hcp_history",
            "tool_payload": {"hcp_name": _extract_hcp_name(message)},
        }

    interaction_markers = [
        "met ",
        "meeting",
        "call with",
        "spoke with",
        "email to",
        "visited",
        "discussion with",
        "log interaction",
    ]
    if any(marker in lowered for marker in interaction_markers):
        return {
            **state,
            "tool_name": "log_interaction",
            "tool_payload": _heuristic_payload_for_log(message),
        }

    followup_markers = [
        "suggest follow up",
        "follow up plan",
        "next step",
        "what should i send",
        "how to follow up",
    ]
    if any(marker in lowered for marker in followup_markers):
        return {
            **state,
            "tool_name": "suggest_followup",
            "tool_payload": {"interaction_id": interaction_id, "message": message},
        }

    return {
        **state,
        "tool_name": "log_interaction",
        "tool_payload": _heuristic_payload_for_log(message),
    }


def execute_tool_node(state: AgentState) -> AgentState:
    tool_name = state.get("tool_name", "log_interaction")
    payload = state.get("tool_payload", {})
    tool_fn = TOOLS_REGISTRY[tool_name]

    with SessionLocal() as db:
        result = tool_fn(db, payload)

    return {**state, "tool_result": result}


def build_response_node(state: AgentState) -> AgentState:
    result = state.get("tool_result", {})
    tool_name = result.get("tool", state.get("tool_name", "unknown"))

    if "error" in result:
        return {
            **state,
            "final_message": f"I could not complete {tool_name}: {result['error']}",
            "suggestion": None,
        }

    interaction_data = serialize_interaction(result.get("interaction"))
    suggestion = None
    if interaction_data:
        suggestion = {
            "parsed": {
                "hcpName": interaction_data["hcp_name"],
                "interactionType": interaction_data["interaction_type"],
                "interactionDate": interaction_data["interaction_date"] or "",
                "interactionTime": interaction_data["interaction_time"] or "",
                "notes": interaction_data["notes"],
                "topics": interaction_data["topics"],
                "materials": interaction_data["materials"],
                "samples": interaction_data["samples"],
                "sentiment": interaction_data["sentiment"],
                "outcome": interaction_data["outcome"],
                "followUpAction": interaction_data["follow_up_action"],
                "followUpDate": interaction_data["follow_up_date"] or "",
            }
        }

    final_message = result.get("summary", f"{tool_name} completed.")
    if result.get("plan"):
        final_message = f"{final_message} {result['plan']}"

    return {
        **state,
        "final_message": final_message,
        "suggestion": suggestion,
    }


@lru_cache
def _compiled_graph():
    graph = StateGraph(AgentState)
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("execute_tool", execute_tool_node)
    graph.add_node("build_response", build_response_node)

    graph.set_entry_point("classify_intent")
    graph.add_edge("classify_intent", "execute_tool")
    graph.add_edge("execute_tool", "build_response")
    graph.add_edge("build_response", END)
    return graph.compile()


def run_agent(message: str, interaction_id: int | None = None) -> dict[str, Any]:
    app = _compiled_graph()
    initial_state: AgentState = {
        "user_message": message,
        "interaction_id": interaction_id,
    }
    result = app.invoke(initial_state)
    tool_result = result.get("tool_result", {})
    interaction_data = serialize_interaction(tool_result.get("interaction"))
    return {
        "message": result.get("final_message", "Action completed."),
        "tool_used": result.get("tool_name", "unknown"),
        "suggestion": result.get("suggestion"),
        "interaction": interaction_data,
    }
