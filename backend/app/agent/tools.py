from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import Interaction
from app.schemas import InteractionCreate, InteractionUpdate
from app.services.interaction_service import create_interaction, update_interaction


def _clean_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    cleaned = []
    for value in values:
        item = value.strip()
        if item and item.lower() not in [x.lower() for x in cleaned]:
            cleaned.append(item)
    return cleaned


def log_interaction_tool(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    interaction_input = InteractionCreate(
        hcp_name=payload.get("hcp_name", "Unknown HCP"),
        interaction_type=payload.get("interaction_type", "Meeting"),
        interaction_date=payload.get("interaction_date"),
        interaction_time=payload.get("interaction_time"),
        notes=payload.get("notes", ""),
        topics=_clean_list(payload.get("topics")),
        materials=_clean_list(payload.get("materials")),
        samples=_clean_list(payload.get("samples")),
        sentiment=payload.get("sentiment", "neutral"),
        outcome=payload.get("outcome", ""),
        follow_up_action=payload.get("follow_up_action", ""),
        follow_up_date=payload.get("follow_up_date"),
    )
    interaction = create_interaction(db, interaction_input)
    return {
        "tool": "log_interaction",
        "interaction_id": interaction.id,
        "interaction": interaction,
        "summary": f"Interaction logged for {interaction.hcp_name}.",
    }


def edit_interaction_tool(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    interaction_id = payload.get("interaction_id")
    if not interaction_id:
        return {"tool": "edit_interaction", "error": "interaction_id is required"}

    update_payload = InteractionUpdate(**payload.get("updates", {}))
    updated = update_interaction(db, int(interaction_id), update_payload)
    if not updated:
        return {"tool": "edit_interaction", "error": "interaction not found"}

    return {
        "tool": "edit_interaction",
        "interaction_id": updated.id,
        "interaction": updated,
        "summary": f"Interaction {updated.id} updated successfully.",
    }


def get_recent_interactions_tool(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    limit = int(payload.get("limit", 5))
    stmt = select(Interaction).order_by(desc(Interaction.created_at)).limit(max(1, min(20, limit)))
    rows = list(db.scalars(stmt).all())
    data = [
        {
            "id": row.id,
            "hcp_name": row.hcp_name,
            "interaction_type": row.interaction_type,
            "interaction_date": row.interaction_date.isoformat() if row.interaction_date else None,
            "sentiment": row.sentiment,
        }
        for row in rows
    ]
    return {
        "tool": "get_recent_interactions",
        "count": len(data),
        "items": data,
        "summary": f"Fetched {len(data)} recent interactions.",
    }


def summarize_hcp_history_tool(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    hcp_name = payload.get("hcp_name")
    if not hcp_name:
        return {"tool": "summarize_hcp_history", "error": "hcp_name is required"}

    stmt = (
        select(Interaction)
        .where(Interaction.hcp_name.ilike(f"%{hcp_name}%"))
        .order_by(desc(Interaction.created_at))
        .limit(30)
    )
    rows = list(db.scalars(stmt).all())
    if not rows:
        return {"tool": "summarize_hcp_history", "summary": "No interactions found for this HCP.", "items": []}

    sentiment_counter: dict[str, int] = defaultdict(int)
    for row in rows:
        sentiment_counter[row.sentiment] += 1

    summary = (
        f"{rows[0].hcp_name} has {len(rows)} logged interactions. "
        f"Positive: {sentiment_counter.get('positive', 0)}, "
        f"Neutral: {sentiment_counter.get('neutral', 0)}, "
        f"Negative: {sentiment_counter.get('negative', 0)}."
    )
    return {
        "tool": "summarize_hcp_history",
        "summary": summary,
        "items": [
            {
                "id": row.id,
                "notes": row.notes[:160],
                "interaction_date": row.interaction_date.isoformat() if row.interaction_date else None,
                "sentiment": row.sentiment,
            }
            for row in rows[:5]
        ],
    }


def suggest_followup_tool(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    interaction_id = payload.get("interaction_id")
    interaction = db.get(Interaction, int(interaction_id)) if interaction_id else None

    if interaction:
        tone = "supportive"
        if interaction.sentiment == "negative":
            tone = "problem-solving"
        elif interaction.sentiment == "positive":
            tone = "expansion-focused"
        plan = (
            f"Use a {tone} tone. Reference previous note: '{interaction.notes[:120]}'. "
            "Propose next discussion within 7-14 days and confirm sample/material usage outcomes."
        )
        return {
            "tool": "suggest_followup",
            "summary": "Follow-up plan generated from interaction record.",
            "plan": plan,
        }

    message = payload.get("message", "")
    plan = (
        "Draft follow-up with three parts: appreciation, one-value statement, and clear next action. "
        f"Context hints: {message[:140]}"
    )
    return {"tool": "suggest_followup", "summary": "Generic follow-up plan generated.", "plan": plan}


TOOLS_REGISTRY = {
    "log_interaction": log_interaction_tool,
    "edit_interaction": edit_interaction_tool,
    "get_recent_interactions": get_recent_interactions_tool,
    "summarize_hcp_history": summarize_hcp_history_tool,
    "suggest_followup": suggest_followup_tool,
}


def serialize_interaction(interaction: Interaction | None) -> dict[str, Any] | None:
    if not interaction:
        return None

    return {
        "id": interaction.id,
        "hcp_name": interaction.hcp_name,
        "interaction_type": interaction.interaction_type,
        "interaction_date": interaction.interaction_date.isoformat() if interaction.interaction_date else None,
        "interaction_time": interaction.interaction_time.isoformat() if interaction.interaction_time else None,
        "notes": interaction.notes,
        "topics": interaction.topics,
        "materials": interaction.materials,
        "samples": interaction.samples,
        "sentiment": interaction.sentiment,
        "outcome": interaction.outcome,
        "follow_up_action": interaction.follow_up_action,
        "follow_up_date": interaction.follow_up_date.isoformat() if interaction.follow_up_date else None,
        "created_at": interaction.created_at.isoformat() if interaction.created_at else datetime.utcnow().isoformat(),
        "updated_at": interaction.updated_at.isoformat() if interaction.updated_at else datetime.utcnow().isoformat(),
    }
