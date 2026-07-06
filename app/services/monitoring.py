"""Monitoring engine: triggered by the scheduler to run checks, apply the failure threshold, record results, and broadcast.

Runs as a background job (not request scope), so it opens its own SessionLocal instead of taking an injected session.
"""

import datetime as dt

from app.database import SessionLocal
from app.repositories import checks as check_repo
from app.repositories import services as service_repo
from app.services.checkers import CHECKERS, check_http
from app.services.notifications import dispatch_status_notification
from app.ws_manager import manager


async def run_check(service_id: int) -> None:
    """Run a single check for one service and record the result, applying the consecutive-failure threshold and status change logging."""
    async with SessionLocal() as db:
        service = await service_repo.get(db, service_id)
        if service is None or not service.enabled:
            return

        checker = CHECKERS.get(service.check_type, check_http)
        raw_status, response_ms = await checker(service)

        if raw_status == "up":
            service.consecutive_fails = 0
            new_status = "up"
        else:
            service.consecutive_fails += 1
            new_status = "down" if service.consecutive_fails >= service.fail_threshold else "degraded"

        check_repo.add_result(db, service.id, raw_status, response_ms, dt.datetime.utcnow())

        status_changed = new_status != service.current_status
        previous_status = service.current_status
        if status_changed:
            check_repo.add_status_event(db, service.id, previous_status, new_status)
            service.current_status = new_status

        service.last_checked_at = dt.datetime.utcnow()
        service.last_response_ms = response_ms

        await db.commit()

        if status_changed:
            await dispatch_status_notification(service.id, service.group_id, previous_status, new_status)

        await manager.broadcast_service_update(
            service.group_id,
            {
                "id": service.id,
                "current_status": service.current_status,
                "last_checked_at": service.last_checked_at.isoformat(),
                "last_response_ms": service.last_response_ms,
            },
        )


async def run_check_for_all_due(now: dt.datetime | None = None) -> None:
    """Called every 10 seconds by the scheduler; only triggers checks for services that are due (per their own interval_sec)."""
    now = now or dt.datetime.utcnow()
    async with SessionLocal() as db:
        services = await service_repo.list_enabled(db)
        due_ids = []
        for s in services:
            if s.last_checked_at is None:
                due_ids.append(s.id)
                continue
            elapsed = (now - s.last_checked_at).total_seconds()
            if elapsed >= s.interval_sec:
                due_ids.append(s.id)

    for sid in due_ids:
        await run_check(sid)


async def purge_old_results(retention_days: int) -> None:
    cutoff = dt.datetime.utcnow() - dt.timedelta(days=retention_days)
    async with SessionLocal() as db:
        await check_repo.delete_before(db, cutoff)
        await db.commit()
