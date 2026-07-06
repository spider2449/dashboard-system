"""Status change notifications: send email / webhook via the notification channels bound to a service group."""

import asyncio
import smtplib
from email.mime.text import MIMEText

import httpx

from app.database import SessionLocal
from app.models import SmtpSettings
from app.repositories import notifications as notification_repo
from app.repositories import services as service_repo

# Only these status transitions count as an "event" worth notifying; ignore up<->degraded jitter
NOTIFIABLE_TRANSITIONS = {
    ("up", "down"),
    ("degraded", "down"),
    ("down", "up"),
    ("degraded", "up"),
    ("unknown", "down"),
}


def _send_email_sync(smtp: SmtpSettings, to_addrs: list[str], subject: str, body: str) -> None:
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = smtp.from_addr
    msg["To"] = ", ".join(to_addrs)

    with smtplib.SMTP(smtp.host, smtp.port, timeout=10) as server:
        if smtp.use_tls:
            server.starttls()
        if smtp.username:
            server.login(smtp.username, smtp.password)
        server.sendmail(smtp.from_addr, to_addrs, msg.as_string())


async def send_email(smtp: SmtpSettings, to_addrs: list[str], subject: str, body: str) -> None:
    try:
        await asyncio.to_thread(_send_email_sync, smtp, to_addrs, subject, body)
    except Exception:
        pass  # Notification failure should not affect the main monitoring flow


async def send_webhook(url: str, payload: dict) -> None:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(url, json=payload)
    except Exception:
        pass


async def dispatch_status_notification(service_id: int, group_id: int, from_status: str, to_status: str) -> None:
    if (from_status, to_status) not in NOTIFIABLE_TRANSITIONS:
        return

    async with SessionLocal() as db:
        service = await service_repo.get(db, service_id)
        if service is None:
            return

        channels = await notification_repo.enabled_channels_for_group(db, group_id)
        if not channels:
            return

        smtp = await notification_repo.get_smtp(db)

        subject = f"[Service Monitor] {service.name} status changed: {from_status} → {to_status}"
        body = f"Service: {service.name}\nStatus change: {from_status} → {to_status}\nTarget: {service.target}"
        payload = {
            "service_id": service.id,
            "service_name": service.name,
            "from_status": from_status,
            "to_status": to_status,
            "target": service.target,
        }

        tasks = []
        for ch in channels:
            if ch.type == "webhook":
                tasks.append(send_webhook(ch.target, payload))
            elif ch.type == "email" and smtp and smtp.enabled:
                to_addrs = [addr.strip() for addr in ch.target.split(",") if addr.strip()]
                if to_addrs:
                    tasks.append(send_email(smtp, to_addrs, subject, body))
        if tasks:
            await asyncio.gather(*tasks)
