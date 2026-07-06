"""Implementations for each check type: http / tcp / ping. Pure I/O, no database access."""

import asyncio
import socket
import time

import httpx

from app.models import Service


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
