import json
from typing import Dict, List

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    """Manages active WebSocket connections per user_id."""

    def __init__(self):
        self._connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.setdefault(user_id, []).append(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        bucket = self._connections.get(user_id, [])
        if ws in bucket:
            bucket.remove(ws)

    async def send_to_user(self, user_id: int, message: dict) -> None:
        for ws in self._connections.get(user_id, []):
            await ws.send_text(json.dumps(message))

    async def broadcast(self, message: dict) -> None:
        for connections in self._connections.values():
            for ws in connections:
                await ws.send_text(json.dumps(message))


manager = ConnectionManager()


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int):
    """
    Real-time channel for a user. The server pushes task-update events here.
    Clients receive: {"event": "task_created", "task_id": 42}
    """
    await manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # keep connection alive; client can send pings
    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)
