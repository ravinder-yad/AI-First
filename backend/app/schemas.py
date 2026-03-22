from datetime import date, datetime, time
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class InteractionType(str, Enum):
    meeting = "Meeting"
    call = "Call"
    email = "Email"


class SentimentType(str, Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class InteractionBase(BaseModel):
    hcp_name: str = Field(min_length=1, max_length=200)
    interaction_type: InteractionType = InteractionType.meeting
    interaction_date: date | None = None
    interaction_time: time | None = None
    notes: str = Field(min_length=1, max_length=4000)
    topics: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    samples: list[str] = Field(default_factory=list)
    sentiment: SentimentType = SentimentType.neutral
    outcome: str = ""
    follow_up_action: str = ""
    follow_up_date: date | None = None


class InteractionCreate(InteractionBase):
    pass


class InteractionUpdate(BaseModel):
    hcp_name: str | None = None
    interaction_type: InteractionType | None = None
    interaction_date: date | None = None
    interaction_time: time | None = None
    notes: str | None = None
    topics: list[str] | None = None
    materials: list[str] | None = None
    samples: list[str] | None = None
    sentiment: SentimentType | None = None
    outcome: str | None = None
    follow_up_action: str | None = None
    follow_up_date: date | None = None


class InteractionResponse(InteractionBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    interaction_id: int | None = None


class ChatResponse(BaseModel):
    message: str
    tool_used: str
    suggestion: dict | None = None
    interaction: InteractionResponse | None = None
