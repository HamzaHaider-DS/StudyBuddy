import uuid
from collections.abc import AsyncGenerator
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models.session import ChatSession
from app.models.user import User

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def async_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def async_db(async_engine):
    session_factory = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def db_session(async_db: AsyncSession):
    yield async_db


@pytest_asyncio.fixture
async def async_client(async_db: AsyncSession):
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield async_db

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def mock_external_dependencies(monkeypatch):
    async def fake_llm_response(messages):
        return {"content": "Mocked assistant response", "tokens_used": 64, "response_time_ms": 14}

    async def fake_llm_stream(messages):
        yield "Mocked assistant response"

    async def fake_rate_limit(user_id, *, limit=None):
        return None

    async def fake_generate_title(*args, **kwargs):
        return None

    class FakeTaskResult:
        def __init__(self, task_id: str):
            self.id = task_id

    def fake_delay(*args, **kwargs):
        return FakeTaskResult("test-task-id")

    monkeypatch.setattr("app.routers.chat.get_chat_completion", fake_llm_response)
    monkeypatch.setattr("app.routers.chat.get_chat_completion_stream", fake_llm_stream)
    monkeypatch.setattr("app.core.rate_limiter.enforce_rate_limit_for_user", fake_rate_limit)
    monkeypatch.setattr("app.routers.export.export_chat_session_task.delay", fake_delay)
    monkeypatch.setattr("app.routers.chat.generate_session_title_task", fake_generate_title)
    monkeypatch.setattr(
        "app.core.rate_limiter.redis_client",
        SimpleNamespace(incr=lambda *args, **kwargs: None, expire=lambda *args, **kwargs: None),
    )


@pytest_asyncio.fixture
async def test_user(async_db: AsyncSession):
    user = User(
        email=f"user-{uuid.uuid4().hex}@example.com",
        hashed_password=hash_password("Password123!"),
        full_name="Test User",
    )
    async_db.add(user)
    await async_db.commit()
    await async_db.refresh(user)
    return user


@pytest.fixture
def auth_headers(test_user: User):
    token = create_access_token(str(test_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def test_session(async_db: AsyncSession, test_user: User):
    session = ChatSession(user_id=test_user.id, title="Test Session")
    async_db.add(session)
    await async_db.commit()
    await async_db.refresh(session)
    return session