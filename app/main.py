from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.deps import get_optional_user
from app.models import User
from app.routers import admin, auth, dashboard
from app.routers.dashboard import visible_group_ids
from app.scheduler import start_scheduler
from app.security import decode_access_token
from app.seed import seed_initial_data
from app.ws_manager import manager

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_initial_data()
    start_scheduler()
    yield


app = FastAPI(title="服務監控 Dashboard", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(dashboard.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")


@app.get("/register")
async def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html")


@app.get("/")
async def dashboard_page(request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "dashboard.html")


@app.get("/service/{service_id}")
async def service_detail_page(service_id: int, request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "service_detail.html", {"service_id": service_id})


@app.get("/admin")
async def admin_page(request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    if not user.is_admin:
        return RedirectResponse("/")
    return templates.TemplateResponse(request, "admin.html")


@app.websocket("/ws/status")
async def ws_status(websocket: WebSocket):
    token = websocket.cookies.get("dashboard_session")
    user_id = decode_access_token(token) if token else None
    if user_id is None:
        await websocket.close(code=4401)
        return

    async with SessionLocal() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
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
