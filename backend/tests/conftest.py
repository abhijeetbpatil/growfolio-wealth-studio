"""Integration tests run against a real Postgres (growfolio_test) and Redis db 15.
Each test runs inside one outer transaction that is rolled back; service-level commits become savepoints."""

import os

os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=os.environ.get(
        "TEST_DATABASE_URL", "postgresql+asyncpg://growfolio:growfolio@localhost:5432/growfolio_test"
    ),
    REDIS_URL=os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15"),
    COOKIE_SECURE="false",
    JWT_SECRET="test-secret-test-secret-test-secret-123",
    SEED_ADMIN_EMAIL="",
    SEED_DEMO_EMAIL="",
)

import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import engine, get_session
from app.core.redis import redis
from app.core.security import hash_password
from app.main import app
from app.models import Tenant, User
from app.platform.rbac import Role
from app.seed import seed_default_tenant
from tests.helpers import PASSWORD


@pytest.fixture(scope="session", autouse=True)
def _migrate() -> None:
    """Build the schema through Alembic so migrations themselves are exercised."""
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).parent.parent,
        env=os.environ.copy(),
        check=True,
    )


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with engine.connect() as conn:
        trans = await conn.begin()
        s = AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
        try:
            yield s
        finally:
            await s.close()
            await trans.rollback()


@pytest.fixture(autouse=True)
async def _clean_redis() -> AsyncIterator[None]:
    await redis.flushdb()
    yield


@pytest.fixture(autouse=True)
def _no_ai_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never reach a real model, whatever the local .env says. AI tests turn it back on with a mock."""
    monkeypatch.setattr(get_settings(), "openai_api_key", None)


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Captures emails instead of enqueuing Celery tasks."""
    from app.worker import tasks

    mock = MagicMock()
    monkeypatch.setattr(tasks.send_email, "delay", mock)
    return mock


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def tenant(session: AsyncSession) -> Tenant:
    return await seed_default_tenant(session)


@pytest.fixture
def make_user(session: AsyncSession, tenant: Tenant) -> Iterator[object]:
    async def _make(
        email: str = "user@example.com", role: Role = Role.USER, tenant_id: object = None
    ) -> User:
        user = User(
            tenant_id=tenant_id or tenant.id,
            email=email,
            password_hash=hash_password(PASSWORD),
            first_name="Test",
            last_name="User",
            role=role,
        )
        session.add(user)
        await session.flush()
        return user

    yield _make
