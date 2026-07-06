import json

from fastapi import WebSocket


class ConnectionManager:
    """Manages connected WebSocket clients, filtering broadcast content by the service groups visible to each user."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, set[int] | None] = {}

    async def connect(self, ws: WebSocket, allowed_group_ids: set[int] | None) -> None:
        await ws.accept()
        self._connections[ws] = allowed_group_ids

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.pop(ws, None)

    async def broadcast_service_update(self, group_id: int, payload: dict) -> None:
        message = json.dumps({"type": "service_update", "data": payload})
        dead = []
        for ws, allowed in self._connections.items():
            if allowed is not None and group_id not in allowed:
                continue
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.pop(ws, None)


manager = ConnectionManager()
