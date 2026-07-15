from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_admin
from app.models import User
from app.schemas import (
    AdminUserCreate,
    GroupIn,
    NotificationChannelIn,
    ServiceIn,
    SmtpSettingsIn,
    TierIn,
    UserTierAssign,
)
from app.services import admin as admin_service

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(get_current_admin)])


# ---------- Users ----------

@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_users(db)


@router.post("/users")
async def create_user(payload: AdminUserCreate, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    user_id = await admin_service.create_user(db, admin, payload)
    return {"id": user_id}


@router.post("/users/{user_id}/approve")
async def approve_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.approve_user(db, admin, user_id)
    return {"message": "Approved"}


@router.post("/users/{user_id}/disable")
async def disable_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.disable_user(db, admin, user_id)
    return {"message": "Disabled"}


@router.post("/users/{user_id}/enable")
async def enable_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.enable_user(db, admin, user_id)
    return {"message": "Enabled"}


@router.delete("/users/{user_id}")
async def delete_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.delete_user(db, admin, user_id)
    return {"message": "Deleted"}


@router.post("/users/{user_id}/reset-password")
async def reset_password(
    user_id: int,
    new_password: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.reset_password(db, admin, user_id, new_password)
    return {"message": "Password reset"}


@router.put("/users/{user_id}/tier")
async def assign_tier(
    user_id: int,
    payload: UserTierAssign,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.assign_tier(db, admin, user_id, payload)
    return {"message": "Tier updated"}


# ---------- Permission Tiers ----------

@router.get("/tiers")
async def list_tiers(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_tiers(db)


@router.post("/tiers")
async def create_tier(payload: TierIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    tier_id = await admin_service.create_tier(db, admin, payload)
    return {"id": tier_id}


@router.put("/tiers/{tier_id}")
async def update_tier(
    tier_id: int, payload: TierIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    await admin_service.update_tier(db, admin, tier_id, payload)
    return {"message": "Updated"}


@router.delete("/tiers/{tier_id}")
async def delete_tier(tier_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.delete_tier(db, admin, tier_id)
    return {"message": "Deleted"}


# ---------- Service Groups ----------

@router.get("/groups")
async def list_groups(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_groups(db)


@router.post("/groups")
async def create_group(payload: GroupIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    group_id = await admin_service.create_group(db, admin, payload)
    return {"id": group_id}


@router.delete("/groups/{group_id}")
async def delete_group(group_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.delete_group(db, admin, group_id)
    return {"message": "Deleted"}


# ---------- Services ----------

@router.get("/services")
async def list_all_services(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_services(db)


@router.post("/services")
async def create_service(payload: ServiceIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    service_id = await admin_service.create_service(db, admin, payload)
    return {"id": service_id}


@router.put("/services/{service_id}")
async def update_service(
    service_id: int,
    payload: ServiceIn,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.update_service(db, admin, service_id, payload)
    return {"message": "Updated"}


@router.delete("/services/{service_id}")
async def delete_service(service_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    await admin_service.delete_service(db, admin, service_id)
    return {"message": "Deleted"}


# ---------- Audit Logs ----------

@router.get("/audit-logs")
async def list_audit_logs(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_audit_logs(db)


# ---------- Notification Channels ----------

@router.get("/notification-channels")
async def list_channels(db: AsyncSession = Depends(get_db)):
    return await admin_service.list_channels(db)


@router.post("/notification-channels")
async def create_channel(
    payload: NotificationChannelIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    channel_id = await admin_service.create_channel(db, admin, payload)
    return {"id": channel_id}


@router.put("/notification-channels/{channel_id}")
async def update_channel(
    channel_id: int,
    payload: NotificationChannelIn,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.update_channel(db, admin, channel_id, payload)
    return {"message": "Updated"}


@router.delete("/notification-channels/{channel_id}")
async def delete_channel(
    channel_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    await admin_service.delete_channel(db, admin, channel_id)
    return {"message": "Deleted"}


# ---------- SMTP Settings ----------

@router.get("/smtp-settings")
async def get_smtp_settings(db: AsyncSession = Depends(get_db)):
    return await admin_service.get_smtp_settings(db)


@router.put("/smtp-settings")
async def update_smtp_settings(
    payload: SmtpSettingsIn, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    await admin_service.update_smtp_settings(db, admin, payload)
    return {"message": "Updated"}
