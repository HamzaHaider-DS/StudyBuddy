import time
import uuid

from fastapi import Depends, HTTPException, status
from redis import asyncio as redis_asyncio

from app.config import settings
from app.core.dependencies import get_current_user
from app.models.user import User

redis_client = redis_asyncio.from_url(settings.REDIS_URL, decode_responses=True)


async def enforce_rate_limit_for_user(user_id: uuid.UUID, *, limit: int | None = None) -> None:
    """Allow up to N messages per rolling hour for a user. Uses Redis INCR + EXPIRE."""
    max_requests = settings.RATE_LIMIT_MESSAGES_PER_HOUR if limit is None else limit
    now = int(time.time())
    window = now // 3600
    key = f"rate_limit:{user_id}:{window}"

    current_count = await redis_client.incr(key)
    if current_count == 1:
        await redis_client.expire(key, 3600)

    if current_count > max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: {max_requests} requests per hour.",
        )


async def rate_limiter(current_user: User = Depends(get_current_user)) -> None:
    await enforce_rate_limit_for_user(current_user.id)
