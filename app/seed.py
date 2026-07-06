import os

from app.database import SessionLocal
from app.models import PermissionTier, User
from app.repositories import tiers as tier_repo
from app.repositories import users as user_repo
from app.security import hash_password

DEFAULT_ADMIN_EMAIL = os.environ.get("DASHBOARD_ADMIN_EMAIL", "admin@example.com")
DEFAULT_ADMIN_PASSWORD = os.environ.get("DASHBOARD_ADMIN_PASSWORD", "admin1234")


async def seed_initial_data() -> None:
    async with SessionLocal() as db:
        if await tier_repo.get_by_name(db, "General User") is None:
            db.add(
                PermissionTier(
                    name="General User",
                    level=10,
                    can_view=True,
                    can_view_history=True,
                    can_manual_check=False,
                    can_customize=True,
                    is_builtin=False,
                )
            )

        if not await user_repo.any_admin_exists(db):
            db.add(
                User(
                    email=DEFAULT_ADMIN_EMAIL,
                    password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
                    display_name="System Administrator",
                    is_admin=True,
                    status="active",
                )
            )
        await db.commit()
