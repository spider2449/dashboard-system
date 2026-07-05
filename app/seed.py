import os

from sqlalchemy import select

from app.database import SessionLocal
from app.models import PermissionTier, User
from app.security import hash_password

DEFAULT_ADMIN_EMAIL = os.environ.get("DASHBOARD_ADMIN_EMAIL", "admin@example.com")
DEFAULT_ADMIN_PASSWORD = os.environ.get("DASHBOARD_ADMIN_PASSWORD", "admin1234")


async def seed_initial_data() -> None:
    async with SessionLocal() as db:
        result = await db.execute(select(PermissionTier).where(PermissionTier.name == "一般使用者"))
        if result.scalar_one_or_none() is None:
            db.add(
                PermissionTier(
                    name="一般使用者",
                    level=10,
                    can_view=True,
                    can_view_history=True,
                    can_manual_check=False,
                    can_customize=True,
                    is_builtin=False,
                )
            )

        admin_result = await db.execute(select(User).where(User.is_admin.is_(True)))
        if admin_result.scalar_one_or_none() is None:
            db.add(
                User(
                    email=DEFAULT_ADMIN_EMAIL,
                    password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
                    display_name="系統管理員",
                    is_admin=True,
                    status="active",
                )
            )
        await db.commit()
