import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.message import Message
from app.models.session import ChatSession
from app.models.usage_log import UsageLog
from app.models.user import User
from app.schemas.user import UserStatsResponse

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/me", response_model=UserStatsResponse)
async def get_user_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session_count = await db.scalar(
        select(func.count(ChatSession.id)).where(ChatSession.user_id == current_user.id)
    )
    message_count = await db.scalar(
        select(func.count(Message.id)).join(ChatSession, ChatSession.id == Message.session_id)
        .where(ChatSession.user_id == current_user.id)
    )
    total_tokens = await db.scalar(
        select(func.coalesce(func.sum(Message.tokens_used), 0)).join(ChatSession, ChatSession.id == Message.session_id)
        .where(ChatSession.user_id == current_user.id)
    )
    avg_response_ms = await db.scalar(
        select(func.avg(Message.response_time_ms)).join(ChatSession, ChatSession.id == Message.session_id)
        .where(ChatSession.user_id == current_user.id)
    )

    return UserStatsResponse(
        total_sessions=session_count or 0,
        total_messages=message_count or 0,
        total_tokens_used=int(total_tokens or 0),
        avg_response_time_ms=float(avg_response_ms) if avg_response_ms is not None else None,
    )
