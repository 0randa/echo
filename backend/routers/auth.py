"""Account registration and login routes (email + bcrypt password hash only)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import config
from database import Account, get_async_db
from middleware.rate_limit import make_rate_limit_dependency
from models.auth import AuthCredentials, AuthResponse
from services.auth import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

login_rate_limit = make_rate_limit_dependency(
    max_requests=config.RATE_LIMIT_LOGIN_PER_15MIN,
    window_seconds=900,
    key_prefix="login",
)


@router.post("/register", response_model=AuthResponse)
async def register(
    credentials: AuthCredentials,
    db: AsyncSession = Depends(get_async_db),
):
    existing = await db.scalar(select(Account).where(Account.email == credentials.email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email already registered")

    user_id = str(uuid.uuid4())
    db.add(
        Account(
            id=user_id,
            email=credentials.email,
            password_hash=hash_password(credentials.password),
        )
    )
    await db.commit()
    return AuthResponse(access_token=create_access_token(user_id))


@router.post("/login", response_model=AuthResponse)
async def login(
    credentials: AuthCredentials,
    db: AsyncSession = Depends(get_async_db),
    _: None = Depends(login_rate_limit),
):
    account = await db.scalar(select(Account).where(Account.email == credentials.email))
    if account is None or not verify_password(credentials.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(access_token=create_access_token(account.id))
