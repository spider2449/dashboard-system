import datetime as dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CheckResult, StatusEvent


def add_result(
    db: AsyncSession, service_id: int, status: str, response_ms: int | None, checked_at: dt.datetime
) -> None:
    db.add(CheckResult(service_id=service_id, status=status, response_ms=response_ms, checked_at=checked_at))


def add_status_event(db: AsyncSession, service_id: int, from_status: str, to_status: str) -> None:
    db.add(StatusEvent(service_id=service_id, from_status=from_status, to_status=to_status))


async def statuses_since(db: AsyncSession, service_id: int, since: dt.datetime) -> list[str]:
    result = await db.execute(
        select(CheckResult.status).where(CheckResult.service_id == service_id, CheckResult.checked_at >= since)
    )
    return list(result.scalars().all())


async def results_since(db: AsyncSession, service_id: int, since: dt.datetime) -> list[CheckResult]:
    result = await db.execute(
        select(CheckResult)
        .where(CheckResult.service_id == service_id, CheckResult.checked_at >= since)
        .order_by(CheckResult.checked_at)
    )
    return list(result.scalars().all())


async def delete_before(db: AsyncSession, cutoff: dt.datetime) -> None:
    result = await db.execute(select(CheckResult).where(CheckResult.checked_at < cutoff))
    for row in result.scalars().all():
        await db.delete(row)
