"""Admin-side business logic: users, permission tiers, groups, services, notification channels, SMTP, audit logs.

Every write operation records an audit entry (audit_repo.log) before committing.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import InvalidInputError, NotFoundError
from app.models import NotificationChannel, PermissionTier, Service, ServiceGroup, SmtpSettings, TierGroupMap, User
from app.repositories import audit as audit_repo
from app.repositories import groups as group_repo
from app.repositories import notifications as notification_repo
from app.repositories import services as service_repo
from app.repositories import tiers as tier_repo
from app.repositories import users as user_repo
from app.schemas import (
    AdminUserCreate,
    GroupIn,
    NotificationChannelIn,
    ServiceIn,
    SmtpSettingsIn,
    TierIn,
    UserTierAssign,
)
from app.security import hash_password


# ---------- Users ----------

async def list_users(db: AsyncSession) -> list[dict]:
    users = await user_repo.list_with_tier(db)
    users = [u for u in users if not u.email.startswith("admin@")]
    return [
        {
            "id": u.id,
            "email": u.email,
            "display_name": u.display_name,
            "status": u.status,
            "is_admin": u.is_admin,
            "tier_id": u.tier_id,
            "tier_name": u.tier.name if u.tier else None,
            "created_at": u.created_at,
        }
        for u in users
    ]


async def create_user(db: AsyncSession, admin: User, payload: AdminUserCreate) -> int:
    if await user_repo.get_by_email(db, payload.email):
        raise InvalidInputError("This email is already registered")
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        status="active",
        tier_id=payload.tier_id,
        is_admin=payload.is_admin,
    )
    db.add(user)
    await db.flush()
    audit_repo.log(db, admin.id, "create_user", target=payload.email)
    await db.commit()
    return user.id


async def _get_user_or_404(db: AsyncSession, user_id: int) -> User:
    user = await user_repo.get_by_id(db, user_id)
    if user is None:
        raise NotFoundError("User does not exist")
    return user


async def approve_user(db: AsyncSession, admin: User, user_id: int) -> None:
    user = await _get_user_or_404(db, user_id)
    user.status = "active"
    audit_repo.log(db, admin.id, "approve_user", target=user.email)
    await db.commit()


async def disable_user(db: AsyncSession, admin: User, user_id: int) -> None:
    user = await _get_user_or_404(db, user_id)
    user.status = "disabled"
    audit_repo.log(db, admin.id, "disable_user", target=user.email)
    await db.commit()


async def enable_user(db: AsyncSession, admin: User, user_id: int) -> None:
    user = await _get_user_or_404(db, user_id)
    user.status = "active"
    audit_repo.log(db, admin.id, "enable_user", target=user.email)
    await db.commit()


async def delete_user(db: AsyncSession, admin: User, user_id: int) -> None:
    user = await _get_user_or_404(db, user_id)
    if user.id == admin.id:
        raise InvalidInputError("Cannot delete yourself")
    audit_repo.log(db, admin.id, "delete_user", target=user.email)
    await db.delete(user)
    await db.commit()


async def reset_password(db: AsyncSession, admin: User, user_id: int, new_password: str) -> None:
    user = await _get_user_or_404(db, user_id)
    user.password_hash = hash_password(new_password)
    audit_repo.log(db, admin.id, "reset_password", target=user.email)
    await db.commit()


async def assign_tier(db: AsyncSession, admin: User, user_id: int, payload: UserTierAssign) -> None:
    user = await _get_user_or_404(db, user_id)
    user.tier_id = payload.tier_id
    user.is_admin = payload.is_admin
    audit_repo.log(db, admin.id, "assign_tier", target=user.email, detail=str(payload.tier_id))
    await db.commit()


# ---------- Permission Tiers ----------

async def list_tiers(db: AsyncSession) -> list[dict]:
    tiers = await tier_repo.list_with_group_links(db)
    return [
        {
            "id": t.id,
            "name": t.name,
            "level": t.level,
            "can_view": t.can_view,
            "can_view_history": t.can_view_history,
            "can_manual_check": t.can_manual_check,
            "can_customize": t.can_customize,
            "is_builtin": t.is_builtin,
            "group_ids": [gl.group_id for gl in t.group_links],
        }
        for t in tiers
    ]


async def create_tier(db: AsyncSession, admin: User, payload: TierIn) -> int:
    tier = PermissionTier(
        name=payload.name,
        level=payload.level,
        can_view=payload.can_view,
        can_view_history=payload.can_view_history,
        can_manual_check=payload.can_manual_check,
        can_customize=payload.can_customize,
    )
    db.add(tier)
    await db.flush()
    for gid in payload.group_ids:
        db.add(TierGroupMap(tier_id=tier.id, group_id=gid))
    audit_repo.log(db, admin.id, "create_tier", target=payload.name)
    await db.commit()
    return tier.id


async def update_tier(db: AsyncSession, admin: User, tier_id: int, payload: TierIn) -> None:
    tier = await tier_repo.get(db, tier_id)
    if tier is None:
        raise NotFoundError("Tier does not exist")
    if tier.is_builtin:
        raise InvalidInputError("Built-in tiers cannot be modified")
    tier.name = payload.name
    tier.level = payload.level
    tier.can_view = payload.can_view
    tier.can_view_history = payload.can_view_history
    tier.can_manual_check = payload.can_manual_check
    tier.can_customize = payload.can_customize

    await tier_repo.replace_group_links(db, tier_id, payload.group_ids)

    audit_repo.log(db, admin.id, "update_tier", target=tier.name)
    await db.commit()


async def delete_tier(db: AsyncSession, admin: User, tier_id: int) -> None:
    tier = await tier_repo.get(db, tier_id)
    if tier is None:
        raise NotFoundError("Tier does not exist")
    if tier.is_builtin:
        raise InvalidInputError("Built-in tiers cannot be deleted")
    audit_repo.log(db, admin.id, "delete_tier", target=tier.name)
    await db.delete(tier)
    await db.commit()


# ---------- Service Groups ----------

async def list_groups(db: AsyncSession) -> list[dict]:
    groups = await group_repo.list_all(db)
    return [{"id": g.id, "name": g.name, "description": g.description} for g in groups]


async def create_group(db: AsyncSession, admin: User, payload: GroupIn) -> int:
    group = ServiceGroup(name=payload.name, description=payload.description)
    db.add(group)
    audit_repo.log(db, admin.id, "create_group", target=payload.name)
    await db.commit()
    return group.id


async def delete_group(db: AsyncSession, admin: User, group_id: int) -> None:
    group = await group_repo.get(db, group_id)
    if group is None:
        raise NotFoundError("Group does not exist")
    audit_repo.log(db, admin.id, "delete_group", target=group.name)
    await db.delete(group)
    await db.commit()


# ---------- Services ----------

def service_to_dict(s: Service) -> dict:
    return {
        "id": s.id,
        "group_id": s.group_id,
        "name": s.name,
        "description": s.description,
        "icon": s.icon,
        "check_type": s.check_type,
        "target": s.target,
        "expected_status": s.expected_status,
        "keyword": s.keyword,
        "interval_sec": s.interval_sec,
        "timeout_sec": s.timeout_sec,
        "fail_threshold": s.fail_threshold,
        "link_url": s.link_url,
        "enabled": s.enabled,
        "sort_order": s.sort_order,
        "current_status": s.current_status,
        "last_checked_at": s.last_checked_at,
        "last_response_ms": s.last_response_ms,
    }


async def list_services(db: AsyncSession) -> list[dict]:
    services = await service_repo.list_all(db)
    return [service_to_dict(s) for s in services]


async def create_service(db: AsyncSession, admin: User, payload: ServiceIn) -> int:
    service = Service(**payload.model_dump())
    db.add(service)
    audit_repo.log(db, admin.id, "create_service", target=payload.name)
    await db.commit()
    return service.id


async def update_service(db: AsyncSession, admin: User, service_id: int, payload: ServiceIn) -> None:
    service = await service_repo.get(db, service_id)
    if service is None:
        raise NotFoundError("Service does not exist")
    for key, value in payload.model_dump().items():
        setattr(service, key, value)
    audit_repo.log(db, admin.id, "update_service", target=service.name)
    await db.commit()


async def delete_service(db: AsyncSession, admin: User, service_id: int) -> None:
    service = await service_repo.get(db, service_id)
    if service is None:
        raise NotFoundError("Service does not exist")
    audit_repo.log(db, admin.id, "delete_service", target=service.name)
    await db.delete(service)
    await db.commit()


# ---------- Audit Logs ----------

async def list_audit_logs(db: AsyncSession) -> list[dict]:
    logs = await audit_repo.list_recent(db)
    return [
        {
            "id": l.id,
            "actor_id": l.actor_id,
            "action": l.action,
            "target": l.target,
            "detail": l.detail,
            "created_at": l.created_at,
        }
        for l in logs
    ]


# ---------- Notification Channels ----------

async def list_channels(db: AsyncSession) -> list[dict]:
    channels = await notification_repo.list_channels_with_links(db)
    return [
        {
            "id": c.id,
            "type": c.type,
            "name": c.name,
            "target": c.target,
            "enabled": c.enabled,
            "group_ids": [gl.group_id for gl in c.group_links],
        }
        for c in channels
    ]


async def create_channel(db: AsyncSession, admin: User, payload: NotificationChannelIn) -> int:
    if payload.type not in ("email", "webhook"):
        raise InvalidInputError("Notification type must be email or webhook")
    channel = NotificationChannel(type=payload.type, name=payload.name, target=payload.target, enabled=payload.enabled)
    db.add(channel)
    await db.flush()
    await notification_repo.replace_channel_links(db, channel.id, payload.group_ids)
    audit_repo.log(db, admin.id, "create_notification_channel", target=payload.name)
    await db.commit()
    return channel.id


async def update_channel(db: AsyncSession, admin: User, channel_id: int, payload: NotificationChannelIn) -> None:
    channel = await notification_repo.get_channel(db, channel_id)
    if channel is None:
        raise NotFoundError("Notification channel does not exist")
    channel.type = payload.type
    channel.name = payload.name
    channel.target = payload.target
    channel.enabled = payload.enabled

    await notification_repo.replace_channel_links(db, channel_id, payload.group_ids)

    audit_repo.log(db, admin.id, "update_notification_channel", target=channel.name)
    await db.commit()


async def delete_channel(db: AsyncSession, admin: User, channel_id: int) -> None:
    channel = await notification_repo.get_channel(db, channel_id)
    if channel is None:
        raise NotFoundError("Notification channel does not exist")
    audit_repo.log(db, admin.id, "delete_notification_channel", target=channel.name)
    await db.delete(channel)
    await db.commit()


# ---------- SMTP Settings ----------

async def get_smtp_settings(db: AsyncSession) -> dict:
    settings = await notification_repo.get_smtp(db)
    if settings is None:
        return {"host": "", "port": 587, "username": "", "password": "", "from_addr": "", "use_tls": True, "enabled": False}
    return {
        "host": settings.host,
        "port": settings.port,
        "username": settings.username,
        "password": settings.password,
        "from_addr": settings.from_addr,
        "use_tls": settings.use_tls,
        "enabled": settings.enabled,
    }


async def update_smtp_settings(db: AsyncSession, admin: User, payload: SmtpSettingsIn) -> None:
    settings = await notification_repo.get_smtp(db)
    if settings is None:
        settings = SmtpSettings()
        db.add(settings)
    settings.host = payload.host
    settings.port = payload.port
    settings.username = payload.username
    settings.password = payload.password
    settings.from_addr = payload.from_addr
    settings.use_tls = payload.use_tls
    settings.enabled = payload.enabled
    audit_repo.log(db, admin.id, "update_smtp_settings")
    await db.commit()
