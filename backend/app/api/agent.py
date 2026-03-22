from fastapi import APIRouter

from app.agent.graph import run_agent
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat", response_model=ChatResponse)
def chat_with_agent(payload: ChatRequest):
    result = run_agent(payload.message, payload.interaction_id)
    return ChatResponse(**result)
