import asyncio
import json
import logging
import uuid
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.models.session import ChatSession

logger = logging.getLogger(__name__)


async def _async_generate_export(session_id_str: str, user_id_str: str) -> dict:
    session_id = uuid.UUID(session_id_str)
    user_id = uuid.UUID(user_id_str)

    async with AsyncSessionLocal() as db:
        query = (
            select(ChatSession)
            .options(selectinload(ChatSession.messages))
            .where(ChatSession.id == session_id, ChatSession.user_id == user_id)
        )
        res = await db.execute(query)
        session = res.scalar_one_or_none()

        if not session:
            raise ValueError(f"Session {session_id} not found or unauthorized.")

        messages = sorted(session.messages, key=lambda m: m.created_at)

        return {
            "session_id": str(session.id),
            "user_id": str(session.user_id),  # Added user_id
            "title": session.title,
            "created_at": session.created_at.isoformat(),
            "total_messages": len(messages),
            "messages": [
                {
                    "id": str(m.id),
                    "role": m.role.value if hasattr(m.role, "value") else str(m.role),
                    "content": m.content,
                    "tokens_used": m.tokens_used,
                    "response_time_ms": m.response_time_ms,
                    "timestamp": m.created_at.isoformat(),
                }
                for m in messages
            ],
        }


@celery_app.task(name="export_chat_session_task", bind=True, max_retries=3, default_retry_delay=5)
def export_chat_session_task(self, session_id: str, user_id: str) -> dict:
    """
    Celery background task: Generates full chat export asynchronously.
    """
    logger.info(f"Starting Celery export task for session_id: {session_id}")
    try:
        # Run async DB query inside synchronous Celery worker process
        result = asyncio.run(_async_generate_export(session_id, user_id))
        logger.info(f"Completed Celery export task for session_id: {session_id}")
        return result
    except ValueError as ve:
        # Do not retry business/permission errors like 'Session not found'
        logger.error(f"Task validation failed: {ve}")
        raise ve
    except Exception as e:
        logger.error(f"Error executing export task: {e}. Retrying...")
        # Trigger Celery retry for transient network or DB connection glitches
        raise self.retry(exc=e)