import asyncio
import datetime as dt
import socket
import time

import httpx
from sqlalchemy import select

from app.database import SessionLocal
from app.models import CheckResult, Service, StatusEvent
from app.notifier import dispatch_status_notification
from app.ws_manager import manager


async def check_http(service: Service) -> tuple[str, int | None]:
    start = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=service.timeout_sec, follow_redirects=True) as client:
            resp = await client.get(service.target)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        if resp.status_code != service.expected_status:
            return "down", elapsed_ms
        if service.keyword and service.keyword not in resp.text:
            return "down", elapsed_ms
        return "up", elapsed_ms
    except Exception:
        return "down", None


async def check_tcp(service: Service) -> tuple[str, int | None]:
    host, _, port_str = service.target.rpartition(":")
    try:
        port = int(port_str)
    except ValueError:
        return "down", None
    start = time.monotonic()
    try:
        await asyncio.wait_for(asyncio.open_connection(host, port), timeout=service.timeout_sec)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return "up", elapsed_ms
    except Exception:
        return "down", None


async def check_ping(service: Service) -> tuple[str, int | None]:
    start = time.monotonic()
    try:
        await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, socket.gethostbyname, service.target),
            timeout=service.timeout_sec,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return "up", elapsed_ms
    except Exception:
        return "down", None


CHECKERS = {"http": check_http, "tcp": check_tcp, "ping": check_ping}


async def run_check(service_id: int) -> None:
    """對單一服務執行一次檢測並寫入結果，套用連續失敗門檻與狀態變化紀錄。"""
    async with SessionLocal() as db:
        service = await db.get(Service, service_id)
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

        db.add(
            CheckResult(
                service_id=service.id,
                status=raw_status,
                response_ms=response_ms,
                checked_at=dt.datetime.utcnow(),
            )
        )

        status_changed = new_status != service.current_status
        previous_status = service.current_status
        if status_changed:
            db.add(
                StatusEvent(
                    service_id=service.id,
                    from_status=previous_status,
                    to_status=new_status,
                )
            )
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
    """由排程每 10 秒呼叫一次；只對到期的服務觸發檢測（依各自 interval_sec）。"""
    now = now or dt.datetime.utcnow()
    async with SessionLocal() as db:
        result = await db.execute(select(Service).where(Service.enabled.is_(True)))
        services = result.scalars().all()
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
        result = await db.execute(select(CheckResult).where(CheckResult.checked_at < cutoff))
        for row in result.scalars().all():
            await db.delete(row)
        await db.commit()
