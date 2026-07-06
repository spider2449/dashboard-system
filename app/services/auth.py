"""Business logic for the registration / login flow (including login-failure lockout)."""

import datetime as dt

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import LOGIN_LOCKOUT_MINUTES, LOGIN_MAX_ATTEMPTS
from app.exceptions import AccountLockedError, AuthError, ForbiddenError, InvalidInputError
from app.models import User
from app.repositories import users as user_repo
from app.security import hash_password, verify_password
from app.services import visibility


async def register(db: AsyncSession, email: str, password: str, display_name: str) -> None:
    if await user_repo.get_by_email(db, email):
        raise InvalidInputError("This email is already registered")
    db.add(
        User(
            email=email,
            password_hash=hash_password(password),
            display_name=display_name,
            status="pending",
        )
    )
    await db.commit()


async def login(db: AsyncSession, email: str, password: str) -> User:
    user = await user_repo.get_by_email(db, email)
    if user is None:
        raise AuthError("Incorrect email or password")

    now = dt.datetime.utcnow()
    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        raise AccountLockedError(f"Account is locked, please try again in {remaining} minute(s)")

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= LOGIN_MAX_ATTEMPTS:
            user.locked_until = now + dt.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
            user.failed_login_count = 0
        await db.commit()
        raise AuthError("Incorrect email or password")

    if user.status == "pending":
        raise ForbiddenError("Account is pending admin approval")
    if user.status == "disabled":
        raise ForbiddenError("Account has been disabled")

    user.failed_login_count = 0
    user.locked_until = None
    await db.commit()
    return user


async def get_profile(db: AsyncSession, user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "is_admin": user.is_admin,
        "tier_id": user.tier_id,
        "theme": user.theme,
        "capabilities": await visibility.get_capabilities(db, user),
    }
