"""Visibility and capability checks — the core of the permission model (SPEC.md §2).

Two-layer authorization: PermissionTier determines capabilities (can_view_history, etc.),
ServiceGroup + TierGroupMap/UserGroupMap determines which service groups are visible; Admins bypass all of it.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ForbiddenError, NotFoundError
from app.models import Service, User
from app.repositories import services as service_repo
from app.repositories import tiers as tier_repo
from app.repositories import users as user_repo

CAPABILITIES = ("can_view", "can_view_history", "can_manual_check", "can_customize")


async def visible_group_ids(user: User, db: AsyncSession) -> set[int] | None:
    """Return the set of group ids visible to the user; None means all are visible (Admin)."""
    if user.is_admin:
        return None

    group_ids: set[int] = set()
    if user.tier_id:
        group_ids.update(await tier_repo.group_ids_for_tier(db, user.tier_id))
    group_ids.update(await user_repo.extra_group_ids(db, user.id))
    return group_ids


async def get_capabilities(db: AsyncSession, user: User) -> dict[str, bool]:
    if user.is_admin:
        return {cap: True for cap in CAPABILITIES}
    tier = await tier_repo.get(db, user.tier_id) if user.tier_id else None
    return {cap: (getattr(tier, cap) if tier else False) for cap in CAPABILITIES}


async def require_capability(db: AsyncSession, user: User, capability: str, detail: str) -> None:
    if user.is_admin:
        return
    tier = await tier_repo.get(db, user.tier_id) if user.tier_id else None
    if not tier or not getattr(tier, capability):
        raise ForbiddenError(detail)


async def get_visible_service(
    db: AsyncSession,
    user: User,
    service_id: int,
    *,
    require_enabled: bool = False,
    forbidden_detail: str = "Not authorized to view this service",
) -> Service:
    service = await service_repo.get(db, service_id)
    if service is None or (require_enabled and not service.enabled):
        raise NotFoundError("Service does not exist")
    allowed = await visible_group_ids(user, db)
    if allowed is not None and service.group_id not in allowed:
        raise ForbiddenError(forbidden_detail)
    return service
