from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Service


async def get(db: AsyncSession, service_id: int) -> Service | None:
    return await db.get(Service, service_id)


async def list_all(db: AsyncSession) -> list[Service]:
    result = await db.execute(select(Service))
    return list(result.scalars().all())


async def list_enabled(db: AsyncSession, group_ids: set[int] | None = None) -> list[Service]:
    """group_ids=None means no filtering (Admin can see everything)."""
    query = select(Service).where(Service.enabled.is_(True)).order_by(Service.sort_order)
    if group_ids is not None:
        query = query.where(Service.group_id.in_(group_ids))
    result = await db.execute(query)
    return list(result.scalars().all())
