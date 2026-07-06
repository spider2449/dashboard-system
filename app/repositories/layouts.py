from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DashboardLayout


async def get_by_user(db: AsyncSession, user_id: int) -> DashboardLayout | None:
    result = await db.execute(select(DashboardLayout).where(DashboardLayout.user_id == user_id))
    return result.scalar_one_or_none()
