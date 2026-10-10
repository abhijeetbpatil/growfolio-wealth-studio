import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant
from app.platform.rbac import Role
from app.seed import seed_default_tenant
from tests.helpers import auth, login


async def _other_tenant(session: AsyncSession) -> Tenant:
    t = await seed_default_tenant(session)
    other = Tenant(
        **{
            c.key: getattr(t, c.key)
            for c in Tenant.__table__.columns
            if c.key not in ("id", "slug", "created_at", "updated_at")
        },
        slug="other",
    )
    session.add(other)
    await session.flush()
    return other


async def test_regular_user_gets_403(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("plain@example.com")
    token = await login(client, "plain@example.com")
    r = await client.get("/api/v1/admin/users", headers=auth(token))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


async def test_tenant_admin_is_pinned_to_own_tenant(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    other = await _other_tenant(session)
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    mine = await make_user("mine@example.com")
    theirs = await make_user("theirs@example.com", tenant_id=other.id)
    token = await login(client, "ta@example.com")

    # Asking for another tenant is ignored: results stay in the admin's own tenant.
    r = await client.get("/api/v1/admin/users", params={"tenant_id": str(other.id)}, headers=auth(token))
    emails = {u["email"] for u in r.json()["items"]}
    assert "mine@example.com" in emails
    assert "theirs@example.com" not in emails

    r = await client.put(
        f"/api/v1/admin/users/{theirs.id}/role", json={"role": "tenant_admin"}, headers=auth(token)
    )
    assert r.status_code == 404
    r = await client.put(
        f"/api/v1/admin/users/{mine.id}/role", json={"role": "super_admin"}, headers=auth(token)
    )
    assert r.status_code == 403
    r = await client.put(
        f"/api/v1/admin/users/{mine.id}/role", json={"role": "tenant_admin"}, headers=auth(token)
    )
    assert r.status_code == 200
    assert r.json()["role"] == "tenant_admin"


async def test_super_admin_sees_all_and_role_change_applies_immediately(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    other = await _other_tenant(session)
    admin = await make_user("sa@example.com", Role.SUPER_ADMIN)
    target = await make_user("t@example.com", tenant_id=other.id)
    admin_token = await login(client, "sa@example.com")
    user_token = await login(client, "t@example.com")

    r = await client.get("/api/v1/admin/users", params={"q": "t@ex"}, headers=auth(admin_token))
    assert {u["email"] for u in r.json()["items"]} == {"t@example.com"}

    assert (await client.get("/api/v1/admin/users", headers=auth(user_token))).status_code == 403
    await client.put(
        f"/api/v1/admin/users/{target.id}/role", json={"role": "tenant_admin"}, headers=auth(admin_token)
    )
    # Same (unexpired) access token now carries admin rights because the role is re-read per request.
    assert (await client.get("/api/v1/admin/users", headers=auth(user_token))).status_code == 200

    r = await client.put(
        f"/api/v1/admin/users/{admin.id}/role", json={"role": "user"}, headers=auth(admin_token)
    )
    assert r.status_code == 403


async def test_deactivation_locks_user_out(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("sa@example.com", Role.SUPER_ADMIN)
    target = await make_user("d@example.com")
    admin_token = await login(client, "sa@example.com")
    user_token = await login(client, "d@example.com")
    r = await client.put(
        f"/api/v1/admin/users/{target.id}/active", json={"is_active": False}, headers=auth(admin_token)
    )
    assert r.status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=auth(user_token))).status_code == 401


async def test_unknown_user_404(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("sa@example.com", Role.SUPER_ADMIN)
    token = await login(client, "sa@example.com")
    r = await client.put(
        f"/api/v1/admin/users/{uuid.uuid4()}/role", json={"role": "user"}, headers=auth(token)
    )
    assert r.status_code == 404
