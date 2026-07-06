from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def log(db: AsyncSession, actor_id: int, action: str, target: str = "", detail: str = "") -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, target=target, detail=detail))


async def list_recent(db: AsyncSession, limit: int = 200) -> list[AuditLog]:
    result = await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    return list(result.scalars().all())
