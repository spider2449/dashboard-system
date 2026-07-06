from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import LayoutSave
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/services")
async def list_services(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_service.list_services(db, user)


@router.get("/services/{service_id}")
async def get_service(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_service.get_service_detail(db, user, service_id)


@router.get("/services/{service_id}/history")
async def service_history(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_service.get_history(db, user, service_id)


@router.post("/services/{service_id}/check")
async def manual_check(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_service.manual_check(db, user, service_id)


@router.get("/dashboard/layout")
async def get_layout(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await dashboard_service.get_layout(db, user)


@router.put("/dashboard/layout")
async def save_layout(payload: LayoutSave, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await dashboard_service.save_layout(db, user, payload.visible_service_ids, payload.order)
    return {"message": "Layout settings saved"}


@router.put("/me/theme")
async def update_theme(theme: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await dashboard_service.set_theme(db, user, theme)
    return {"theme": theme}
