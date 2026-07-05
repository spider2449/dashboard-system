import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import LOGIN_LOCKOUT_MINUTES, LOGIN_MAX_ATTEMPTS
from app.database import get_db
from app.deps import get_current_user
from app.models import PermissionTier, User
from app.schemas import LoginRequest, RegisterRequest
from app.security import COOKIE_NAME, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="此 Email 已被註冊")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        status="pending",
    )
    db.add(user)
    await db.commit()
    return {"message": "註冊成功，請等待管理員審核後才能登入"}


@router.post("/login")
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="帳號或密碼錯誤")

    now = dt.datetime.utcnow()
    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(status_code=423, detail=f"帳號已鎖定，請於 {remaining} 分鐘後再試")

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= LOGIN_MAX_ATTEMPTS:
            user.locked_until = now + dt.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
            user.failed_login_count = 0
        await db.commit()
        raise HTTPException(status_code=401, detail="帳號或密碼錯誤")

    if user.status == "pending":
        raise HTTPException(status_code=403, detail="帳號尚待管理員審核")
    if user.status == "disabled":
        raise HTTPException(status_code=403, detail="帳號已被停用")

    user.failed_login_count = 0
    user.locked_until = None
    await db.commit()

    token = create_access_token(user.id)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 12,
    )
    return {"message": "登入成功", "is_admin": user.is_admin}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"message": "已登出"}


@router.get("/me")
async def me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if user.is_admin:
        capabilities = {"can_view": True, "can_view_history": True, "can_manual_check": True, "can_customize": True}
    else:
        tier = await db.get(PermissionTier, user.tier_id) if user.tier_id else None
        capabilities = {
            "can_view": tier.can_view if tier else False,
            "can_view_history": tier.can_view_history if tier else False,
            "can_manual_check": tier.can_manual_check if tier else False,
            "can_customize": tier.can_customize if tier else False,
        }
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "is_admin": user.is_admin,
        "tier_id": user.tier_id,
        "theme": user.theme,
        "capabilities": capabilities,
    }
