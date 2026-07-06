"""Dashboard view business logic: service list, detail, history, manual check, layout, and theme."""

import datetime as dt
import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import InvalidInputError
from app.models import DashboardLayout, User
from app.repositories import checks as check_repo
from app.repositories import groups as group_repo
from app.repositories import layouts as layout_repo
from app.repositories import services as service_repo
from app.services import monitoring, visibility


async def compute_uptime(db: AsyncSession, service_id: int) -> float | None:
    since = dt.datetime.utcnow() - dt.timedelta(hours=24)
    statuses = await check_repo.statuses_since(db, service_id, since)
    if not statuses:
        return None
    up_count = sum(1 for s in statuses if s == "up")
    return round(up_count / len(statuses) * 100, 1)


async def list_services(db: AsyncSession, user: User) -> list[dict]:
    allowed = await visibility.visible_group_ids(user, db)
    if allowed is not None and not allowed:
        return []
    services = await service_repo.list_enabled(db, allowed)
    groups = await group_repo.names_by_id(db)

    out = []
    for s in services:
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
                "uptime_24h": await compute_uptime(db, s.id),
            }
        )
    return out


async def get_service_detail(db: AsyncSession, user: User, service_id: int) -> dict:
    service = await visibility.get_visible_service(db, user, service_id, require_enabled=True)
    group = await group_repo.get(db, service.group_id)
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
        "uptime_24h": await compute_uptime(db, service.id),
    }


async def get_history(db: AsyncSession, user: User, service_id: int) -> list[dict]:
    await visibility.require_capability(db, user, "can_view_history", "No permission to view history")
    await visibility.get_visible_service(db, user, service_id)

    since = dt.datetime.utcnow() - dt.timedelta(hours=24)
    rows = await check_repo.results_since(db, service_id, since)
    return [{"status": r.status, "response_ms": r.response_ms, "checked_at": r.checked_at} for r in rows]


async def manual_check(db: AsyncSession, user: User, service_id: int) -> dict:
    await visibility.require_capability(db, user, "can_manual_check", "No permission to run manual checks")
    service = await visibility.get_visible_service(db, user, service_id, forbidden_detail="Not authorized to operate this service")

    await monitoring.run_check(service_id)
    await db.refresh(service)
    return {"status": service.current_status, "last_response_ms": service.last_response_ms}


async def get_layout(db: AsyncSession, user: User) -> dict:
    layout = await layout_repo.get_by_user(db, user.id)
    if layout is None:
        return {"visible_service_ids": None, "order": []}
    return json.loads(layout.layout_json)


async def save_layout(db: AsyncSession, user: User, visible_service_ids: list[int], order: list[int]) -> None:
    layout = await layout_repo.get_by_user(db, user.id)
    data = json.dumps({"visible_service_ids": visible_service_ids, "order": order})
    if layout is None:
        db.add(DashboardLayout(user_id=user.id, layout_json=data))
    else:
        layout.layout_json = data
    await db.commit()


async def set_theme(db: AsyncSession, user: User, theme: str) -> None:
    if theme not in ("light", "dark"):
        raise InvalidInputError("Invalid theme")
    user.theme = theme
    await db.commit()
