from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ServiceGroup


async def get(db: AsyncSession, group_id: int) -> ServiceGroup | None:
    return await db.get(ServiceGroup, group_id)


async def list_all(db: AsyncSession) -> list[ServiceGroup]:
    result = await db.execute(select(ServiceGroup))
    return list(result.scalars().all())


async def names_by_id(db: AsyncSession) -> dict[int, str]:
    return {g.id: g.name for g in await list_all(db)}
