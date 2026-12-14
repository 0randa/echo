"""Shared pytest fixtures for Echo backend tests (in-memory async SQLite + mocked services)."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import main as main_module
from database import Base, get_async_db
from main import app
from middleware.rate_limit import _rate_limiter

SAMPLE_VECTOR = [0.05] * 384

_test_engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
_TestSessionLocal = async_sessionmaker(
    _test_engine, class_=AsyncSession, expire_on_commit=False
)


async def override_get_async_db():
    async with _TestSessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    _rate_limiter.clear_all()
    yield
    _rate_limiter.clear_all()


@pytest.fixture(autouse=True)
async def setup_test_database():
    app.dependency_overrides[get_async_db] = override_get_async_db
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides.pop(get_async_db, None)


@pytest.fixture
def db_session_factory():
    return _TestSessionLocal


@pytest.fixture
def client():
    """FastAPI TestClient with startup DB/Elastic lifecycle hooks stubbed out."""
    with (
        patch.object(main_module, "init_db", new_callable=AsyncMock),
        patch.object(main_module, "init_elasticsearch", new_callable=AsyncMock),
        patch.object(main_module, "close_anonymiser", new_callable=AsyncMock),
        patch.object(main_module, "close_elasticsearch", new_callable=AsyncMock),
    ):
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client


def register_and_auth_headers(
    client: TestClient,
    email: str = "alice.fictional@example.com",
    password: str = "fictional-pass-123",
) -> dict[str, str]:
    resp = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
