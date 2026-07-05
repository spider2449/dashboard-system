import asyncio
import smtplib
from email.mime.text import MIMEText

import httpx
from sqlalchemy import select

from app.database import SessionLocal
from app.models import NotificationChannel, NotificationChannelGroupMap, Service, SmtpSettings

# 只有這些狀態轉換代表「事件」值得通知；忽略 up<->degraded 之間的抖動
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
        pass  # 通知失敗不應影響監控主流程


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
        service = await db.get(Service, service_id)
        if service is None:
            return

        result = await db.execute(
            select(NotificationChannel)
            .join(NotificationChannelGroupMap, NotificationChannelGroupMap.channel_id == NotificationChannel.id)
            .where(NotificationChannelGroupMap.group_id == group_id, NotificationChannel.enabled.is_(True))
        )
        channels = result.scalars().all()
        if not channels:
            return

        smtp_result = await db.execute(select(SmtpSettings).limit(1))
        smtp = smtp_result.scalar_one_or_none()

        subject = f"[服務監控] {service.name} 狀態變化：{from_status} → {to_status}"
        body = f"服務：{service.name}\n狀態變化：{from_status} → {to_status}\n目標：{service.target}"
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
