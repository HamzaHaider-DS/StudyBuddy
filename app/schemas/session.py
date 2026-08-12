import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.message import MessageResponse


class SessionCreate(BaseModel):
    title: str = Field(default="New Chat", max_length=255)


class SessionResponse(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SessionDetailResponse(SessionResponse):
    """Used for GET /sessions/{id} — includes the full message history."""
    messages: list[MessageResponse] = []