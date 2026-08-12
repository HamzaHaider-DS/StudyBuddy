import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.message import MessageRole


class MessageResponse(BaseModel):
    id: uuid.UUID
    role: MessageRole
    content: str
    tokens_used: int | None
    response_time_ms: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
    
class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse