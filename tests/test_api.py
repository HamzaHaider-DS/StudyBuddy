import uuid

import pytest
from fastapi import status
from httpx import AsyncClient

from app.core.security import create_access_token
from app.models.message import MessageRole
from app.models.user import User


@pytest.mark.asyncio
async def test_register_user_success(async_client: AsyncClient):
    payload = {
        "email": f"newuser-{uuid.uuid4().hex}@example.com",
        "password": "Password123!",
        "full_name": "New User",
    }

    response = await async_client.post("/auth/register", json=payload)

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == payload["email"]
    assert data["full_name"] == payload["full_name"]


@pytest.mark.asyncio
async def test_login_user_success(async_client: AsyncClient, test_user: User):
    form = {"username": test_user.email, "password": "Password123!"}

    response = await async_client.post("/auth/login", data=form)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_password(async_client: AsyncClient, test_user: User):
    response = await async_client.post(
        "/auth/login",
        data={"username": test_user.email, "password": "WrongPassword!"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_create_chat_session(async_client: AsyncClient, auth_headers: dict[str, str]):
    response = await async_client.post("/sessions", json={"title": "My new session"}, headers=auth_headers)

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["title"] == "My new session"
    assert "id" in data


@pytest.mark.asyncio
async def test_get_user_sessions(async_client: AsyncClient, auth_headers: dict[str, str], test_session):
    response = await async_client.get("/sessions", headers=auth_headers)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert any(item["id"] == str(test_session.id) for item in data)


@pytest.mark.asyncio
async def test_unauthorized_session_access(async_client: AsyncClient, db_session, test_user: User):
    second_user = User(
        email=f"other-{uuid.uuid4().hex}@example.com",
        hashed_password="hashed-pass",
        full_name="Other User",
    )
    db_session.add(second_user)
    await db_session.commit()
    await db_session.refresh(second_user)

    other_session = type("SessionStub", (), {})()
    other_session.id = uuid.uuid4()
    other_session.user_id = second_user.id
    other_session.title = "Other user session"

    from app.models.session import ChatSession

    created = ChatSession(user_id=second_user.id, title="Other user session")
    db_session.add(created)
    await db_session.commit()
    await db_session.refresh(created)

    token = create_access_token(str(test_user.id))
    response = await async_client.get(f"/sessions/{created.id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio
async def test_send_chat_message(async_client: AsyncClient, auth_headers: dict[str, str], test_session):
    response = await async_client.post(
        f"/chat/{test_session.id}",
        json={"content": "Hello there"},
        headers=auth_headers,
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["user_message"]["content"] == "Hello there"
    assert data["assistant_message"]["content"] == "Mocked assistant response"


@pytest.mark.asyncio
async def test_get_session_messages(async_client: AsyncClient, auth_headers: dict[str, str], db_session, test_session):
    from app.models.message import Message

    db_session.add(
        Message(
            session_id=test_session.id,
            role=MessageRole.USER,
            content="first message",
        )
    )
    db_session.add(
        Message(
            session_id=test_session.id,
            role=MessageRole.ASSISTANT,
            content="reply message",
        )
    )
    await db_session.commit()

    response = await async_client.get(f"/sessions/{test_session.id}/messages", headers=auth_headers)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 2
    assert {item["content"] for item in data} == {"first message", "reply message"}


@pytest.mark.asyncio
async def test_trigger_session_export(async_client: AsyncClient, auth_headers: dict[str, str], test_session):
    response = await async_client.post(f"/export/{test_session.id}", headers=auth_headers)

    assert response.status_code == status.HTTP_202_ACCEPTED
    data = response.json()
    assert "task_id" in data
    assert data["status_url"].endswith(data["task_id"])


@pytest.mark.asyncio
async def test_get_user_stats(async_client: AsyncClient, auth_headers: dict[str, str], db_session, test_user: User):
    from app.models.message import Message
    from app.models.session import ChatSession

    session = ChatSession(user_id=test_user.id, title="Stats session")
    db_session.add(session)
    await db_session.commit()
    await db_session.refresh(session)

    db_session.add(
        Message(
            session_id=session.id,
            role=MessageRole.USER,
            content="stats message",
            tokens_used=12,
            response_time_ms=100,
        )
    )
    db_session.add(
        Message(
            session_id=session.id,
            role=MessageRole.ASSISTANT,
            content="stats reply",
            tokens_used=15,
            response_time_ms=200,
        )
    )
    await db_session.commit()

    response = await async_client.get("/stats/me", headers=auth_headers)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_sessions"] >= 1
    assert data["total_messages"] >= 2
    assert data["total_tokens_used"] >= 27


@pytest.mark.asyncio
async def test_rate_limit_exceeded(async_client: AsyncClient, auth_headers: dict[str, str], test_session):
    from fastapi import HTTPException

    async def fake_limit(user_id, *, limit=None):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")

    import app.core.rate_limiter as rate_limiter_module

    rate_limiter_module.enforce_rate_limit_for_user = fake_limit

    response = await async_client.post(
        f"/chat/{test_session.id}",
        json={"content": "Too many requests"},
        headers=auth_headers,
    )

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS


@pytest.mark.asyncio
async def test_protected_route_without_token(async_client: AsyncClient):
    response = await async_client.get("/sessions")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
