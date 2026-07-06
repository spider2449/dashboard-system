from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import NotificationChannel, NotificationChannelGroupMap, SmtpSettings


async def get_channel(db: AsyncSession, channel_id: int) -> NotificationChannel | None:
    return await db.get(NotificationChannel, channel_id)


async def list_channels_with_links(db: AsyncSession) -> list[NotificationChannel]:
    result = await db.execute(select(NotificationChannel).options(selectinload(NotificationChannel.group_links)))
    return list(result.scalars().all())


async def enabled_channels_for_group(db: AsyncSession, group_id: int) -> list[NotificationChannel]:
    result = await db.execute(
        select(NotificationChannel)
        .join(NotificationChannelGroupMap, NotificationChannelGroupMap.channel_id == NotificationChannel.id)
        .where(NotificationChannelGroupMap.group_id == group_id, NotificationChannel.enabled.is_(True))
    )
    return list(result.scalars().all())


async def replace_channel_links(db: AsyncSession, channel_id: int, group_ids: list[int]) -> None:
    existing = await db.execute(
        select(NotificationChannelGroupMap).where(NotificationChannelGroupMap.channel_id == channel_id)
    )
    for row in existing.scalars().all():
        await db.delete(row)
    await db.flush()
    for gid in group_ids:
        db.add(NotificationChannelGroupMap(channel_id=channel_id, group_id=gid))


async def get_smtp(db: AsyncSession) -> SmtpSettings | None:
    result = await db.execute(select(SmtpSettings).limit(1))
    return result.scalar_one_or_none()
