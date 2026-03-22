from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas import InteractionCreate, InteractionResponse, InteractionUpdate
from app.services.interaction_service import (
    create_interaction,
    get_interaction_by_id,
    list_interactions,
    update_interaction,
)

router = APIRouter(prefix="/interactions", tags=["interactions"])


@router.get("", response_model=list[InteractionResponse])
def get_interactions(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    return list_interactions(db, limit)


@router.post("", response_model=InteractionResponse, status_code=201)
def create_interaction_route(payload: InteractionCreate, db: Session = Depends(get_db)):
    return create_interaction(db, payload)


@router.get("/{interaction_id}", response_model=InteractionResponse)
def get_interaction(interaction_id: int, db: Session = Depends(get_db)):
    interaction = get_interaction_by_id(db, interaction_id)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return interaction


@router.put("/{interaction_id}", response_model=InteractionResponse)
def update_interaction_route(interaction_id: int, payload: InteractionUpdate, db: Session = Depends(get_db)):
    updated = update_interaction(db, interaction_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return updated
