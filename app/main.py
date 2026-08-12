import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.core.logging import setup_logging
from app.database import init_db
from app.routers import auth, chat, export, sessions, stats


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        setup_logging()
        await init_db()
        yield
    except (asyncio.CancelledError, KeyboardInterrupt):
        raise


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Q&A chatbot backend with session memory.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(chat.router)
app.include_router(export.router)
app.include_router(stats.router)


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME}