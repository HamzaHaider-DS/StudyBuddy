import time
import uuid
from app.services.background_service import generate_session_title_task

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_current_user_ws
from app.core.rate_limiter import enforce_rate_limit_for_user, rate_limiter
from app.core.websocket_manager import ConnectionManager
from app.database import AsyncSessionLocal, get_db
from app.models.message import MessageRole
from app.models.user import User
from app.repositories.message_repository import create_message, get_messages_by_session
from app.repositories.session_repository import get_session_by_id
from app.schemas.message import ChatRequest, ChatResponse
from app.services.llm_service import (
    LLMServiceError,
    get_chat_completion,
    get_chat_completion_stream,
)

router = APIRouter(prefix="/chat", tags=["chat"])
manager = ConnectionManager()


@router.post("/{session_id}", response_model=ChatResponse)
async def send_message(
    session_id: uuid.UUID,
    payload: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_ok: None = Depends(rate_limiter),
):
    session = await get_session_by_id(db, session_id, current_user.id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    # Fetch history before adding current message to check if this is the first message
    history = await get_messages_by_session(db, session_id)
    is_first_message = len(history) == 0

    # Save the user's message
    user_message = await create_message(
        db, session_id=session_id, role=MessageRole.USER, content=payload.content
    )

    # Build full conversation history context
    llm_messages = [{"role": m.role.value, "content": m.content} for m in history]
    llm_messages.append({"role": MessageRole.USER.value, "content": payload.content})

    try:
        result = await get_chat_completion(llm_messages)
    except LLMServiceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    assistant_message = await create_message(
        db,
        session_id=session_id,
        role=MessageRole.ASSISTANT,
        content=result["content"],
        tokens_used=result["tokens_used"],
        response_time_ms=result["response_time_ms"],
    )

    # If first message, schedule background task to auto-generate session title
    if is_first_message:
        background_tasks.add_task(
            generate_session_title_task,
            session_id=session_id,
            user_id=current_user.id,
            first_message=payload.content,
        )

    return ChatResponse(user_message=user_message, assistant_message=assistant_message)


@router.websocket("/ws/{session_id}")
async def websocket_chat(
    websocket: WebSocket,
    session_id: uuid.UUID,
    token: str = Query(...),
):
    session_key = str(session_id)
    await websocket.accept()

    # 1. Authenticate user and verify session with short-lived DB connection
    async with AsyncSessionLocal() as db:
        try:
            user = await get_current_user_ws(websocket, token=token, db=db)
        except Exception:
            return

        session = await get_session_by_id(db, session_id, user.id)
        if session is None:
            await websocket.send_json({"error": "Session not found or access denied"})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    manager.connect(websocket, session_key)

    try:
        while True:
            user_text = await websocket.receive_text()
            if not user_text or not user_text.strip():
                continue

            # Enforce WebSocket rate limit
            try:
                await enforce_rate_limit_for_user(user.id)
            except HTTPException as e:
                await websocket.send_json({"error": e.detail})
                continue

            # 2. Save User Message & Fetch History using short-lived DB connection
            async with AsyncSessionLocal() as db:
                try:
                    user_message = await create_message(
                        db,
                        session_id=session_id,
                        role=MessageRole.USER,
                        content=user_text.strip(),
                    )
                    await db.commit()
                except Exception:
                    await db.rollback()
                    await websocket.send_json({"error": "Failed to save user message"})
                    continue

                history = await get_messages_by_session(db, session_id)
                llm_messages = [{"role": m.role.value, "content": m.content} for m in history]

            # 3. Stream response tokens from LLM
            start_time = time.perf_counter()
            full_assistant_response = ""

            try:
                async for chunk in get_chat_completion_stream(llm_messages):
                    full_assistant_response += chunk
                    await manager.send_personal_message(chunk, websocket)

                elapsed_ms = int((time.perf_counter() - start_time) * 1000)

                # 4. Save Assistant Message using short-lived DB connection
                async with AsyncSessionLocal() as db:
                    assistant_message = await create_message(
                        db,
                        session_id=session_id,
                        role=MessageRole.ASSISTANT,
                        content=full_assistant_response,
                        tokens_used=None,
                        response_time_ms=elapsed_ms,
                    )
                    await db.commit()
                    assistant_id = str(assistant_message.id)

                await websocket.send_json({"event": "end", "assistant_message_id": assistant_id})

            except LLMServiceError as e:
                await websocket.send_json({"error": str(e)})
            except Exception as exc:
                await websocket.send_json({"error": f"Streaming failed: {exc}"})

    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, session_key)
        try:
            await websocket.close()
        except Exception:
            pass