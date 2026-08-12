import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message, MessageRole


async def create_message(
    db: AsyncSession,
    *,
    session_id: uuid.UUID,
    role: MessageRole,
    content: str,
    tokens_used: int | None = None,
    response_time_ms: int | None = None,
) -> Message:
    message = Message(
        session_id=session_id,
        role=role,
        content=content,
        tokens_used=tokens_used,
        response_time_ms=response_time_ms,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def get_messages_by_session(db: AsyncSession, session_id: uuid.UUID) -> list[Message]:
    result = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    )
    return list(result.scalars().all())