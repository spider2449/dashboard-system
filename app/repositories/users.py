from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import User, UserGroupMap


async def get_by_id(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def list_with_tier(db: AsyncSession) -> list[User]:
    result = await db.execute(select(User).options(selectinload(User.tier)))
    return list(result.scalars().all())


async def any_admin_exists(db: AsyncSession) -> bool:
    result = await db.execute(select(User.id).where(User.is_admin.is_(True)).limit(1))
    return result.scalar_one_or_none() is not None


async def extra_group_ids(db: AsyncSession, user_id: int) -> set[int]:
    result = await db.execute(select(UserGroupMap.group_id).where(UserGroupMap.user_id == user_id))
    return set(result.scalars().all())
