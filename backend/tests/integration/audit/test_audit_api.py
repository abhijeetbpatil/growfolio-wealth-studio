from datetime import date, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.audit.service import record
from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant

API = "/api/v1/admin/audit"


async def test_audit_log_is_for_admins_only(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user()
    me = auth(await login(client, "user@example.com"))
    assert (await client.get(API, headers=me)).status_code == 403


async def test_tenant_admin_sees_only_their_tenant(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin_user = await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    other = await other_tenant(session)
    await make_user("root@example.com", role=Role.SUPER_ADMIN, tenant_id=other.id)
    record(session, "wallet.credit", actor_id=admin_user.id, tenant_id=admin_user.tenant_id, entity_id="e1")
    record(session, "wallet.debit", tenant_id=other.id, entity_id="e2")
    record(session, "auth.login_failed")  # no tenant: only super admins see it
    await session.flush()

    admin = auth(await login(client, "admin@example.com"))
    root = auth(await login(client, "root@example.com"))

    page = (await client.get(API, params={"action": "wallet."}, headers=admin)).json()
    assert [r["action"] for r in page["items"]] == ["wallet.credit"]
    assert page["items"][0]["actor_email"] == "admin@example.com"
    # Asking for another tenant doesn't widen a tenant admin's view.
    r = await client.get(API, params={"tenant_id": str(other.id), "action": "wallet."}, headers=admin)
    assert [x["action"] for x in r.json()["items"]] == ["wallet.credit"]
    assert "wallet.debit" not in (await client.get(f"{API}/actions", headers=admin)).json()

    everything = (await client.get(API, headers=root)).json()["items"]
    assert {"wallet.credit", "wallet.debit", "auth.login_failed"} <= {r["action"] for r in everything}
    only_other = (await client.get(API, params={"tenant_id": str(other.id)}, headers=root)).json()["items"]
    assert {r["action"] for r in only_other} == {"wallet.debit", "auth.login"}


async def test_filters(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin_user = await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    record(
        session,
        "catalog.coupon_created",
        actor_id=admin_user.id,
        tenant_id=admin_user.tenant_id,
        entity_id="c1",
    )
    await session.flush()
    admin = auth(await login(client, "admin@example.com"))

    async def actions(**params: str) -> list[str]:
        r = await client.get(API, params=params, headers=admin)
        assert r.status_code == 200, r.text
        return [x["action"] for x in r.json()["items"]]

    assert await actions(action="catalog.coupon_created") == ["catalog.coupon_created"]
    assert await actions(action="catalog") == []  # no trailing dot: exact match only
    assert await actions(ref="c1") == ["catalog.coupon_created"]
    assert "catalog.coupon_created" in await actions(actor="ADMIN@")
    assert await actions(actor="nobody") == []
    today = date.today()
    assert "catalog.coupon_created" in await actions(start=str(today - timedelta(days=1)), end=str(today))
    assert await actions(start=str(today + timedelta(days=1))) == []

    r = await client.get(
        API, params={"start": str(today), "end": str(today - timedelta(days=1))}, headers=admin
    )
    assert r.json()["error"]["code"] == "invalid_range"
