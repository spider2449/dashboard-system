"""WebSocket real-time status broadcast; authenticates via cookie and computes visible groups during the handshake."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.database import SessionLocal
from app.repositories import users as user_repo
from app.security import COOKIE_NAME, decode_access_token
from app.services.visibility import visible_group_ids
from app.ws_manager import manager

router = APIRouter()


@router.websocket("/ws/status")
async def ws_status(websocket: WebSocket):
    token = websocket.cookies.get(COOKIE_NAME)
    user_id = decode_access_token(token) if token else None
    if user_id is None:
        await websocket.close(code=4401)
        return

    async with SessionLocal() as db:
        user = await user_repo.get_by_id(db, user_id)
        if user is None or user.status != "active":
            await websocket.close(code=4401)
            return
        allowed = await visible_group_ids(user, db)

    await manager.connect(websocket, allowed)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
