"""HTML page routes: auth is enforced via redirect to /login (not API-style 401/403)."""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.deps import get_optional_user

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter(tags=["pages"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")


@router.get("/register")
async def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html")


@router.get("/")
async def dashboard_page(request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "dashboard.html")


@router.get("/service/{service_id}")
async def service_detail_page(service_id: int, request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    return templates.TemplateResponse(request, "service_detail.html", {"service_id": service_id})


@router.get("/admin")
async def admin_page(request: Request, user=Depends(get_optional_user)):
    if user is None or user.status != "active":
        return RedirectResponse("/login")
    if not user.is_admin:
        return RedirectResponse("/")
    return templates.TemplateResponse(request, "admin.html")
