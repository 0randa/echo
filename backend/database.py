"""Async SQLAlchemy setup and minimal account/ownership models.

PostgreSQL holds only:
1. accounts: id, email, bcrypt password_hash
2. message_themes: account_id -> message_id -> theme_category ownership link

Raw thought text is never persisted here, and Elasticsearch never receives account_id.
"""

import os
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, String
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from config import config


def _build_async_url(raw_url: str) -> str:
    if "sqlite" in raw_url.lower() or os.getenv("USE_SQLITE", "false").lower() == "true":
        if raw_url.startswith("sqlite+aiosqlite:"):
            return raw_url
        if raw_url.startswith("sqlite:"):
            return raw_url.replace("sqlite:", "sqlite+aiosqlite:", 1)
        return "sqlite+aiosqlite:///./test_auth.db"
    return (
        raw_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
        .replace("postgresql://", "postgresql+asyncpg://")
    )


_ASYNC_URL = _build_async_url(config.DATABASE_URL)
_ENGINE_KWARGS = (
    {}
    if _ASYNC_URL.startswith("sqlite")
    else {"pool_pre_ping": True, "pool_size": 5, "max_overflow": 10}
)

async_engine = create_async_engine(_ASYNC_URL, **_ENGINE_KWARGS)
AsyncSessionLocal = async_sessionmaker(
    async_engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


class Account(Base):
    """Minimal user account: email + bcrypt password hash only."""

    __tablename__ = "accounts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Account(id={self.id})>"


class MessageTheme(Base):
    """Links account_id -> message_id -> theme_category for delete/advice ownership checks."""

    __tablename__ = "message_themes"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    account_id = Column(String, nullable=False, index=True)
    message_id = Column(String, nullable=False, index=True)
    theme_category = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<MessageTheme(message_id={self.message_id}, theme={self.theme_category})>"


async def get_async_db():
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
