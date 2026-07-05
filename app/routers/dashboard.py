import datetime as dt
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checker import run_check
from app.database import get_db
from app.deps import get_current_user
from app.models import CheckResult, DashboardLayout, PermissionTier, Service, ServiceGroup, TierGroupMap, User, UserGroupMap
from app.schemas import LayoutSave

router = APIRouter(prefix="/api", tags=["dashboard"])


async def visible_group_ids(user: User, db: AsyncSession) -> set[int] | None:
    """回傳使用者可見的群組 id 集合；None 代表全部可見（Admin）。"""
    if user.is_admin:
        return None

    group_ids: set[int] = set()
    if user.tier_id:
        result = await db.execute(select(TierGroupMap.group_id).where(TierGroupMap.tier_id == user.tier_id))
        group_ids.update(result.scalars().all())

    result = await db.execute(select(UserGroupMap.group_id).where(UserGroupMap.user_id == user.id))
    group_ids.update(result.scalars().all())
    return group_ids


@router.get("/services")
async def list_services(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    allowed = await visible_group_ids(user, db)
    query = select(Service).where(Service.enabled.is_(True)).order_by(Service.sort_order)
    if allowed is not None:
        if not allowed:
            return []
        query = query.where(Service.group_id.in_(allowed))
    result = await db.execute(query)
    services = result.scalars().all()

    group_result = await db.execute(select(ServiceGroup))
    groups = {g.id: g.name for g in group_result.scalars().all()}

    out = []
    for s in services:
        uptime_pct = await compute_uptime(db, s.id)
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "icon": s.icon,
                "group_id": s.group_id,
                "group_name": groups.get(s.group_id, ""),
                "link_url": s.link_url,
                "current_status": s.current_status,
                "last_checked_at": s.last_checked_at,
                "last_response_ms": s.last_response_ms,
                "uptime_24h": uptime_pct,
            }
        )
    return out


@router.get("/services/{service_id}")
async def get_service(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = await db.get(Service, service_id)
    if service is None or not service.enabled:
        raise HTTPException(status_code=404, detail="服務不存在")
    allowed = await visible_group_ids(user, db)
    if allowed is not None and service.group_id not in allowed:
        raise HTTPException(status_code=403, detail="無權檢視此服務")

    group = await db.get(ServiceGroup, service.group_id)
    uptime_pct = await compute_uptime(db, service.id)
    return {
        "id": service.id,
        "name": service.name,
        "description": service.description,
        "icon": service.icon,
        "group_id": service.group_id,
        "group_name": group.name if group else "",
        "check_type": service.check_type,
        "target": service.target if user.is_admin else None,
        "interval_sec": service.interval_sec,
        "link_url": service.link_url,
        "current_status": service.current_status,
        "last_checked_at": service.last_checked_at,
        "last_response_ms": service.last_response_ms,
        "uptime_24h": uptime_pct,
    }


async def compute_uptime(db: AsyncSession, service_id: int) -> float | None:
    since = dt.datetime.utcnow() - dt.timedelta(hours=24)
    result = await db.execute(
        select(CheckResult.status).where(CheckResult.service_id == service_id, CheckResult.checked_at >= since)
    )
    statuses = result.scalars().all()
    if not statuses:
        return None
    up_count = sum(1 for s in statuses if s == "up")
    return round(up_count / len(statuses) * 100, 1)


@router.get("/services/{service_id}/history")
async def service_history(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not user.is_admin:
        tier = await db.get(PermissionTier, user.tier_id) if user.tier_id else None
        if not tier or not tier.can_view_history:
            raise HTTPException(status_code=403, detail="無檢視歷史紀錄權限")
    allowed = await visible_group_ids(user, db)
    service = await db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="服務不存在")
    if allowed is not None and service.group_id not in allowed:
        raise HTTPException(status_code=403, detail="無權檢視此服務")

    since = dt.datetime.utcnow() - dt.timedelta(hours=24)
    result = await db.execute(
        select(CheckResult)
        .where(CheckResult.service_id == service_id, CheckResult.checked_at >= since)
        .order_by(CheckResult.checked_at)
    )
    rows = result.scalars().all()
    return [{"status": r.status, "response_ms": r.response_ms, "checked_at": r.checked_at} for r in rows]


@router.post("/services/{service_id}/check")
async def manual_check(service_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not user.is_admin:
        tier = await db.get(PermissionTier, user.tier_id) if user.tier_id else None
        if not tier or not tier.can_manual_check:
            raise HTTPException(status_code=403, detail="無手動檢測權限")
    allowed = await visible_group_ids(user, db)
    service = await db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="服務不存在")
    if allowed is not None and service.group_id not in allowed:
        raise HTTPException(status_code=403, detail="無權操作此服務")

    await run_check(service_id)
    await db.refresh(service)
    return {"status": service.current_status, "last_response_ms": service.last_response_ms}


@router.get("/dashboard/layout")
async def get_layout(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DashboardLayout).where(DashboardLayout.user_id == user.id))
    layout = result.scalar_one_or_none()
    if layout is None:
        return {"visible_service_ids": None, "order": []}
    data = json.loads(layout.layout_json)
    return data


@router.put("/dashboard/layout")
async def save_layout(payload: LayoutSave, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DashboardLayout).where(DashboardLayout.user_id == user.id))
    layout = result.scalar_one_or_none()
    data = json.dumps({"visible_service_ids": payload.visible_service_ids, "order": payload.order})
    if layout is None:
        layout = DashboardLayout(user_id=user.id, layout_json=data)
        db.add(layout)
    else:
        layout.layout_json = data
    await db.commit()
    return {"message": "已儲存版面設定"}


@router.put("/me/theme")
async def update_theme(theme: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if theme not in ("light", "dark"):
        raise HTTPException(status_code=400, detail="無效主題")
    user.theme = theme
    await db.commit()
    return {"theme": theme}
