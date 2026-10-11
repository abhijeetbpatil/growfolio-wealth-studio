from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import CartItem, Coupon, NetWorthSnapshot, Order, Recommendation, Tenant, User
from app.platform.rbac import Role
from app.seed_demo import EXPIRED_PICK, FIRM_SLUG, seed
from tests.helpers import PASSWORD

ADMIN, MEMBER = "abhijeet.demo@example.com", "smita.demo@example.com"


@pytest.fixture
def demo_env(monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "demo_admin_email", ADMIN)
    monkeypatch.setattr(s, "demo_admin_password", SecretStr(PASSWORD))
    monkeypatch.setattr(s, "demo_member_email", MEMBER)
    monkeypatch.setattr(s, "demo_member_password", SecretStr(PASSWORD))


async def _user(session: AsyncSession, email: str) -> User:
    return await session.scalar(select(User).where(User.email == email)) or pytest.fail(f"no {email}")


async def _count(session: AsyncSession, model: type, *where: object) -> int:
    return await session.scalar(select(func.count()).select_from(model).where(*where)) or 0  # type: ignore[arg-type]


async def test_refuses_in_production(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "environment", "production")
    with pytest.raises(SystemExit):
        await seed(session)


async def test_skips_without_demo_people(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "demo_admin_email", None)
    assert await seed(session) is False


async def test_builds_the_story_once_and_rebuilds_on_reset(session: AsyncSession, demo_env: None) -> None:
    assert await seed(session) is True

    abhijeet, smita = await _user(session, ADMIN), await _user(session, MEMBER)
    assert abhijeet.role == Role.SUPER_ADMIN
    assert smita.role == Role.USER
    assert await _count(session, Order, Order.user_id == smita.id) == 3
    assert await _count(session, CartItem, CartItem.user_id == smita.id) == 1
    for person in (abhijeet, smita):
        assert await _count(session, NetWorthSnapshot, NetWorthSnapshot.user_id == person.id) == 24
    first = await session.scalar(select(func.min(Order.created_at)).where(Order.user_id == smita.id))
    assert first is not None and first < datetime.now(UTC) - timedelta(days=100)
    first50 = await session.scalar(select(Coupon).where(Coupon.code == "FIRST50"))
    assert first50 is not None and first50.uses == first50.max_uses
    expired = await session.scalar(select(Recommendation).where(Recommendation.title == EXPIRED_PICK))
    assert expired is not None and expired.expires_on < datetime.now(UTC).date()
    assert await session.scalar(select(Tenant.id).where(Tenant.slug == FIRM_SLUG))
    orders_before = await _count(session, Order)

    assert await seed(session) is False  # already there: nothing changes
    assert await _count(session, Order) == orders_before

    assert await seed(session, reset=True) is True
    assert await _count(session, Order) == orders_before
    assert (await _user(session, ADMIN)).id == abhijeet.id  # the accounts survive a reset
