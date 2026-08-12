from __future__ import annotations

from fastapi import WebSocket


class ConnectionManager:
    """Manage active WebSocket connections grouped by session ID."""

    def __init__(self) -> None:
        self.active_connections: dict[str, list[WebSocket]] = {}

    def connect(self, websocket: WebSocket, session_id: str) -> None:
        if session_id not in self.active_connections:
            self.active_connections[session_id] = []
        self.active_connections[session_id].append(websocket)

    def disconnect(self, websocket: WebSocket, session_id: str) -> None:
        if session_id not in self.active_connections:
            return

        self.active_connections[session_id] = [
            connection for connection in self.active_connections[session_id] if connection != websocket
        ]

        if not self.active_connections[session_id]:
            del self.active_connections[session_id]

    async def send_personal_message(self, message: str, websocket: WebSocket) -> None:
        await websocket.send_text(message)
