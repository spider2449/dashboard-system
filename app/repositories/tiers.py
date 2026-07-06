from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import PermissionTier, TierGroupMap


async def get(db: AsyncSession, tier_id: int) -> PermissionTier | None:
    return await db.get(PermissionTier, tier_id)


async def get_by_name(db: AsyncSession, name: str) -> PermissionTier | None:
    result = await db.execute(select(PermissionTier).where(PermissionTier.name == name))
    return result.scalar_one_or_none()


async def list_with_group_links(db: AsyncSession) -> list[PermissionTier]:
    result = await db.execute(select(PermissionTier).options(selectinload(PermissionTier.group_links)))
    return list(result.scalars().all())


async def group_ids_for_tier(db: AsyncSession, tier_id: int) -> set[int]:
    result = await db.execute(select(TierGroupMap.group_id).where(TierGroupMap.tier_id == tier_id))
    return set(result.scalars().all())


async def replace_group_links(db: AsyncSession, tier_id: int, group_ids: list[int]) -> None:
    existing = await db.execute(select(TierGroupMap).where(TierGroupMap.tier_id == tier_id))
    for row in existing.scalars().all():
        await db.delete(row)
    await db.flush()
    for gid in group_ids:
        db.add(TierGroupMap(tier_id=tier_id, group_id=gid))
