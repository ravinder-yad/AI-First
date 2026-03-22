from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import Interaction
from app.schemas import InteractionCreate, InteractionUpdate


def create_interaction(db: Session, payload: InteractionCreate) -> Interaction:
    interaction = Interaction(**payload.model_dump())
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


def update_interaction(db: Session, interaction_id: int, payload: InteractionUpdate) -> Interaction | None:
    interaction = get_interaction_by_id(db, interaction_id)
    if not interaction:
        return None

    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(interaction, key, value)

    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


def list_interactions(db: Session, limit: int = 50) -> list[Interaction]:
    stmt = select(Interaction).order_by(desc(Interaction.created_at)).limit(limit)
    return list(db.scalars(stmt).all())


def get_interaction_by_id(db: Session, interaction_id: int) -> Interaction | None:
    return db.get(Interaction, interaction_id)
