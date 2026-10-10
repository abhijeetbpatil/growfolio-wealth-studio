from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant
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
