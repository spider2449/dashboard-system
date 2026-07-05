from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import get_current_admin
from app.models import (
    AuditLog,
    NotificationChannel,
    NotificationChannelGroupMap,
    PermissionTier,
    Service,
    ServiceGroup,
    SmtpSettings,
    TierGroupMap,
    User,
)
from app.schemas import GroupIn, NotificationChannelIn, ServiceIn, SmtpSettingsIn, TierIn, UserTierAssign
from app.security import hash_password

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(get_current_admin)])


async def log_action(db: AsyncSession, actor_id: int, action: str, target: str = "", detail: str = ""):
    db.add(AuditLog(actor_id=actor_id, action=action, target=target, detail=detail))


# ---------- Users ----------

@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).options(selectinload(User.tier)))
    users = result.scalars().all()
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


@router.post("/users/{user_id}/approve")
async def approve_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    user.status = "active"
    await log_action(db, admin.id, "approve_user", target=user.email)
    await db.commit()
    return {"message": "已核准"}


@router.post("/users/{user_id}/disable")
async def disable_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    user.status = "disabled"
    await log_action(db, admin.id, "disable_user", target=user.email)
    await db.commit()
    return {"message": "已停用"}


@router.delete("/users/{user_id}")
async def delete_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="無法刪除自己")
    await log_action(db, admin.id, "delete_user", target=user.email)
    await db.delete(user)
    await db.commit()
    return {"message": "已刪除"}


@router.post("/users/{user_id}/reset-password")
async def reset_password(
    user_id: int,
    new_password: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    user.password_hash = hash_password(new_password)
    await log_action(db, admin.id, "reset_password", target=user.email)
    await db.commit()
    return {"message": "密碼已重設"}


@router.put("/users/{user_id}/tier")
async def assign_tier(
    user_id: int,
    payload: UserTierAssign,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    user.tier_id = payload.tier_id
    user.is_admin = payload.is_admin
    await log_action(db, admin.id, "assign_tier", target=user.email, detail=str(payload.tier_id))
    await db.commit()
    return {"message": "已更新權限階層"}


# ---------- Permission Tiers ----------

@router.get("/tiers")
async def list_tiers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PermissionTier).options(selectinload(PermissionTier.group_links))
    )
    tiers = result.scalars().all()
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


@router.post("/tiers")
async def create_tier(payload: TierIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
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
    await log_action(db, admin.id, "create_tier", target=payload.name)
    await db.commit()
    return {"id": tier.id}


@router.put("/tiers/{tier_id}")
async def update_tier(
    tier_id: int, payload: TierIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    tier = await db.get(PermissionTier, tier_id)
    if tier is None:
        raise HTTPException(status_code=404, detail="階層不存在")
    if tier.is_builtin:
        raise HTTPException(status_code=400, detail="內建階層無法修改")
    tier.name = payload.name
    tier.level = payload.level
    tier.can_view = payload.can_view
    tier.can_view_history = payload.can_view_history
    tier.can_manual_check = payload.can_manual_check
    tier.can_customize = payload.can_customize

    existing = await db.execute(select(TierGroupMap).where(TierGroupMap.tier_id == tier_id))
    for row in existing.scalars().all():
        await db.delete(row)
    await db.flush()
    for gid in payload.group_ids:
        db.add(TierGroupMap(tier_id=tier_id, group_id=gid))

    await log_action(db, admin.id, "update_tier", target=tier.name)
    await db.commit()
    return {"message": "已更新"}


@router.delete("/tiers/{tier_id}")
async def delete_tier(tier_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    tier = await db.get(PermissionTier, tier_id)
    if tier is None:
        raise HTTPException(status_code=404, detail="階層不存在")
    if tier.is_builtin:
        raise HTTPException(status_code=400, detail="內建階層無法刪除")
    await log_action(db, admin.id, "delete_tier", target=tier.name)
    await db.delete(tier)
    await db.commit()
    return {"message": "已刪除"}


# ---------- Service Groups ----------

@router.get("/groups")
async def list_groups(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ServiceGroup))
    return [{"id": g.id, "name": g.name, "description": g.description} for g in result.scalars().all()]


@router.post("/groups")
async def create_group(payload: GroupIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    group = ServiceGroup(name=payload.name, description=payload.description)
    db.add(group)
    await log_action(db, admin.id, "create_group", target=payload.name)
    await db.commit()
    return {"id": group.id}


@router.delete("/groups/{group_id}")
async def delete_group(group_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    group = await db.get(ServiceGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="群組不存在")
    await log_action(db, admin.id, "delete_group", target=group.name)
    await db.delete(group)
    await db.commit()
    return {"message": "已刪除"}


# ---------- Services ----------

@router.get("/services")
async def list_all_services(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Service))
    services = result.scalars().all()
    return [service_to_dict(s) for s in services]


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


@router.post("/services")
async def create_service(payload: ServiceIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    service = Service(**payload.model_dump())
    db.add(service)
    await log_action(db, admin.id, "create_service", target=payload.name)
    await db.commit()
    return {"id": service.id}


@router.put("/services/{service_id}")
async def update_service(
    service_id: int,
    payload: ServiceIn,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    service = await db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="服務不存在")
    for key, value in payload.model_dump().items():
        setattr(service, key, value)
    await log_action(db, admin.id, "update_service", target=service.name)
    await db.commit()
    return {"message": "已更新"}


@router.delete("/services/{service_id}")
async def delete_service(service_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    service = await db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="服務不存在")
    await log_action(db, admin.id, "delete_service", target=service.name)
    await db.delete(service)
    await db.commit()
    return {"message": "已刪除"}


@router.get("/audit-logs")
async def list_audit_logs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200))
    logs = result.scalars().all()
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

@router.get("/notification-channels")
async def list_channels(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(NotificationChannel).options(selectinload(NotificationChannel.group_links))
    )
    channels = result.scalars().all()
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


@router.post("/notification-channels")
async def create_channel(
    payload: NotificationChannelIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    if payload.type not in ("email", "webhook"):
        raise HTTPException(status_code=400, detail="通知類型須為 email 或 webhook")
    channel = NotificationChannel(type=payload.type, name=payload.name, target=payload.target, enabled=payload.enabled)
    db.add(channel)
    await db.flush()
    for gid in payload.group_ids:
        db.add(NotificationChannelGroupMap(channel_id=channel.id, group_id=gid))
    await log_action(db, admin.id, "create_notification_channel", target=payload.name)
    await db.commit()
    return {"id": channel.id}


@router.put("/notification-channels/{channel_id}")
async def update_channel(
    channel_id: int,
    payload: NotificationChannelIn,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    channel = await db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="通知管道不存在")
    channel.type = payload.type
    channel.name = payload.name
    channel.target = payload.target
    channel.enabled = payload.enabled

    existing = await db.execute(
        select(NotificationChannelGroupMap).where(NotificationChannelGroupMap.channel_id == channel_id)
    )
    for row in existing.scalars().all():
        await db.delete(row)
    await db.flush()
    for gid in payload.group_ids:
        db.add(NotificationChannelGroupMap(channel_id=channel_id, group_id=gid))

    await log_action(db, admin.id, "update_notification_channel", target=channel.name)
    await db.commit()
    return {"message": "已更新"}


@router.delete("/notification-channels/{channel_id}")
async def delete_channel(
    channel_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    channel = await db.get(NotificationChannel, channel_id)
    if channel is None:
        raise HTTPException(status_code=404, detail="通知管道不存在")
    await log_action(db, admin.id, "delete_notification_channel", target=channel.name)
    await db.delete(channel)
    await db.commit()
    return {"message": "已刪除"}


# ---------- SMTP Settings ----------

@router.get("/smtp-settings")
async def get_smtp_settings(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SmtpSettings).limit(1))
    settings = result.scalar_one_or_none()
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


@router.put("/smtp-settings")
async def update_smtp_settings(
    payload: SmtpSettingsIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(SmtpSettings).limit(1))
    settings = result.scalar_one_or_none()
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
    await log_action(db, admin.id, "update_smtp_settings")
    await db.commit()
    return {"message": "已更新"}
