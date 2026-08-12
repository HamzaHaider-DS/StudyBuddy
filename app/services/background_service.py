import logging
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.repositories.session_repository import get_session_by_id
from app.services.llm_service import get_chat_completion, LLMServiceError

logger = logging.getLogger(__name__)


async def generate_session_title_task(session_id: uuid.UUID, user_id: uuid.UUID, first_message: str):
    """
    Background task: Generates a short 3-5 word title for a new session based on the first prompt.
    """
    async with AsyncSessionLocal() as db:
        session = await get_session_by_id(db, session_id, user_id)
        if not session:
            return

        # Only generate title if it's still default
        if session.title != "New Chat":
            return

        prompt_messages = [
            {
                "role": "system",
                "content": "You are a title generator. Generate a concise 3 to 5 word title for a chat session based on the user's first message. Return ONLY the title text. Do not use quotes or punctuation."
            },
            {"role": "user", "content": first_message}
        ]

        try:
            result = await get_chat_completion(prompt_messages)
            title = result["content"].strip()[:100]  # Truncate if too long
            session.title = title
            await db.commit()
            logger.info(f"Auto-generated title for session {session_id}: '{title}'")
        except LLMServiceError as e:
            logger.error(f"Failed to auto-generate title for session {session_id}: {e}")