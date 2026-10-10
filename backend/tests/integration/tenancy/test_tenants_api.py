from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Tenant
from app.platform.rbac import Role
from tests.helpers import PASSWORD, auth, login

API = "/api/v1/admin/tenants"
NEW = {
    "slug": "Acme-Wealth",
    "name": "Acme Wealth",
    "owner_first_name": "Asha",
    "owner_last_name": "Rao",
    "owner_email": "Owner@Acme.example",
    "address_line1": "1 MG Road",
    "city": "Pune",
    "state": "Maharashtra",
    "country": "India",
    "postal_code": "411001",
}


async def test_only_super_admins_manage_tenants(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    admin = auth(await login(client, "admin@example.com"))
    assert (await client.get(API, headers=admin)).status_code == 403
    assert (await client.post(API, json=NEW, headers=admin)).status_code == 403


async def test_create_update_and_list(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    await make_user("root@example.com", role=Role.SUPER_ADMIN)
    root = auth(await login(client, "root@example.com"))

    r = await client.post(API, json=NEW, headers=root)
    assert r.status_code == 201, r.text
    acme = r.json()
    assert (acme["slug"], acme["owner_email"], acme["is_active"]) == (
        "acme-wealth",
        "owner@acme.example",
        True,
    )
    assert (await client.post(API, json=NEW, headers=root)).status_code == 409
    assert (await client.post(API, json=NEW | {"slug": "-bad-"}, headers=root)).status_code == 422
    assert (
        await client.post(API, json=NEW | {"slug": "x2", "logo_url": "http://a.b/l.png"}, headers=root)
    ).status_code == 422

    r = await client.patch(
        f"{API}/{acme['id']}", json={"city": "Mumbai", "owner_phone": "+91 98200 00000"}, headers=root
    )
    assert (r.json()["city"], r.json()["slug"]) == ("Mumbai", "acme-wealth")
    assert (await client.patch(f"{API}/{acme['id']}", json={"slug": "new"}, headers=root)).status_code == 422

    page = (await client.get(f"{API}?q=acme", headers=root)).json()
    assert [(t["slug"], t["user_count"], t["is_default"]) for t in page["items"]] == [
        ("acme-wealth", 0, False)
    ]
    default = (await client.get(f"{API}?q=growfolio", headers=root)).json()["items"][0]
    assert default["is_default"] is True
    actions = set(await session.scalars(select(AuditLog.action).where(AuditLog.action.like("tenant.%"))))
    assert actions == {"tenant.created", "tenant.updated"}


async def test_switching_a_tenant_off_locks_its_users_out(
    client: AsyncClient,
    session: AsyncSession,
    tenant: Tenant,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    await make_user("root@example.com", role=Role.SUPER_ADMIN)
    root = auth(await login(client, "root@example.com"))
    acme_id = (await client.post(API, json=NEW, headers=root)).json()["id"]
    await make_user("member@acme.example", tenant_id=acme_id)
    r = await client.post(
        "/api/v1/auth/token",
        data={"grant_type": "password", "username": "member@acme.example", "password": PASSWORD},
    )
    member = auth(r.json()["access_token"])
    refresh_cookie = r.cookies
    assert (await client.get("/api/v1/auth/me", headers=member)).status_code == 200

    r = await client.put(f"{API}/{acme_id}/active", json={"is_active": False}, headers=root)
    assert r.json()["is_active"] is False
    assert (await client.get("/api/v1/auth/me", headers=member)).status_code == 401
    r = await client.post(
        "/api/v1/auth/token",
        data={"grant_type": "password", "username": "member@acme.example", "password": PASSWORD},
    )
    assert r.status_code == 401
    client.cookies = refresh_cookie
    assert (await client.post("/api/v1/auth/token", data={"grant_type": "refresh_token"})).status_code == 401

    await client.put(f"{API}/{acme_id}/active", json={"is_active": True}, headers=root)
    assert (await client.get("/api/v1/auth/me", headers=member)).status_code == 200
    # The same refresh cookie works again, so the 401 above came from the tenant check.
    assert (await client.post("/api/v1/auth/token", data={"grant_type": "refresh_token"})).status_code == 200
    client.cookies.clear()

    r = await client.put(f"{API}/{tenant.id}/active", json={"is_active": False}, headers=root)
    assert r.status_code == 403
