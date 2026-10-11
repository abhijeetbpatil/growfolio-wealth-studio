from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant, User
from app.modules.wallet.application.service import lock_wallet, post_entry
from app.modules.wallet.domain.ledger import EntryKind
from app.seed import seed_default_tenant

PASSWORD = "correct-horse-battery"


async def login(client: AsyncClient, email: str, password: str = PASSWORD) -> str:
    r = await client.post(
        "/api/v1/auth/token", data={"grant_type": "password", "username": email, "password": password}
    )
    assert r.status_code == 200, r.text
    return str(r.json()["access_token"])


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def other_tenant(session: AsyncSession, slug: str = "other") -> Tenant:
    """A second tenant, copied from the default one."""
    t = await seed_default_tenant(session)
    other = Tenant(
        **{
            c.key: getattr(t, c.key)
            for c in Tenant.__table__.columns
            if c.key not in ("id", "slug", "created_at", "updated_at")
        },
        slug=slug,
    )
    session.add(other)
    await session.flush()
    return other


async def fund(session: AsyncSession, u: User, amount: int) -> None:
    """Puts money in a user's wallet."""
    w = await lock_wallet(session, u.id, u.tenant_id)
    post_entry(session, w, EntryKind.CREDIT, Decimal(amount), "Test top-up")
    await session.flush()
