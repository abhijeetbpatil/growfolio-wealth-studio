from datetime import timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant
from tests.integration.marketplace.shop import API, TODAY, buy, fund, make_coupon, make_rec, make_type


async def test_catalogue_admin_needs_permission(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user()
    me = auth(await login(client, "user@example.com"))
    for path in ("types", "recommendations", "coupons"):
        assert (await client.get(f"{API}/admin/marketplace/{path}", headers=me)).status_code == 403
    assert (await client.get(f"{API}/admin/sales", headers=me)).status_code == 403


async def test_validation_and_delete_guards(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    buyer = await make_user()
    admin = auth(await login(client, "admin@example.com"))
    type_id = await make_type(client, admin)

    dup = await client.post(
        f"{API}/admin/marketplace/types", json={"kind": "gold", "name": "monthly sip PICKS"}, headers=admin
    )
    assert dup.status_code == 409

    bad = await client.post(
        f"{API}/admin/marketplace/recommendations",
        json={"type_id": type_id, "title": "x" * 5, "price": "600", "list_price": "500"},
        headers=admin,
    )
    assert bad.status_code == 422
    r = await client.post(
        f"{API}/admin/marketplace/recommendations",
        json={
            "type_id": type_id,
            "title": "Bad link",
            "summary": "s",
            "category": "debt",
            "suggested_amount": "1",
            "tenure": "1y",
            "expected_return": "7%",
            "list_price": "1",
            "price": "1",
            "published_on": str(TODAY),
            "expires_on": str(TODAY),
            "instrument": "Bond",
            "research_notes": "n",
            "links": ["javascript:alert(1)"],
        },
        headers=admin,
    )
    assert r.status_code == 422

    rec = await make_rec(client, admin, type_id)
    r = await client.patch(
        f"{API}/admin/marketplace/recommendations/{rec}", json={"price": "900"}, headers=admin
    )
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_value")
    r = await client.patch(
        f"{API}/admin/marketplace/recommendations/{rec}", json={"title": None}, headers=admin
    )
    assert r.status_code == 400

    assert (await client.delete(f"{API}/admin/marketplace/types/{type_id}", headers=admin)).status_code == 409

    me = auth(await login(client, "user@example.com"))
    await fund(client, admin, buyer.id, "400")
    await client.put(f"{API}/marketplace/cart/{rec}", headers=me)
    assert (await buy(client, me)).status_code == 201
    assert (
        await client.delete(f"{API}/admin/marketplace/recommendations/{rec}", headers=admin)
    ).status_code == 409

    unsold = await make_rec(client, admin, type_id, title="Never sold")
    assert (
        await client.delete(f"{API}/admin/marketplace/recommendations/{unsold}", headers=admin)
    ).status_code == 204


async def test_coupon_admin(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    admin = auth(await login(client, "admin@example.com"))
    cid = await make_coupon(client, admin, code="diwali-25", percent_off=25, allowed_emails=["A@Example.com"])
    page = (await client.get(f"{API}/admin/marketplace/coupons", headers=admin)).json()
    assert page["items"][0]["code"] == "DIWALI-25"
    assert page["items"][0]["allowed_emails"] == ["a@example.com"]

    r = await client.post(
        f"{API}/admin/marketplace/coupons",
        json={"code": "DIWALI-25", "percent_off": 5, "expires_on": str(TODAY)},
        headers=admin,
    )
    assert r.status_code == 409
    bad = {"code": "X1", "percent_off": 101, "expires_on": str(TODAY)}
    assert (await client.post(f"{API}/admin/marketplace/coupons", json=bad, headers=admin)).status_code == 422

    r = await client.patch(
        f"{API}/admin/marketplace/coupons/{cid}", json={"allowed_emails": None, "max_uses": 3}, headers=admin
    )
    assert (r.json()["allowed_emails"], r.json()["max_uses"]) == (None, 3)
    assert (await client.delete(f"{API}/admin/marketplace/coupons/{cid}", headers=admin)).status_code == 204


async def test_tenant_admins_only_see_their_catalogue(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    other = await other_tenant(session)
    await make_user("theirs@example.com", role=Role.TENANT_ADMIN, tenant_id=other.id)
    await make_user("root@example.com", role=Role.SUPER_ADMIN)
    mine = auth(await login(client, "admin@example.com"))
    theirs = auth(await login(client, "theirs@example.com"))
    root = auth(await login(client, "root@example.com"))

    type_id = await make_type(client, mine)
    rec = await make_rec(client, mine, type_id)
    cid = await make_coupon(client, mine)
    assert (await client.get(f"{API}/admin/marketplace/types", headers=theirs)).json() == []
    assert (
        await client.get(f"{API}/admin/marketplace/recommendations/{rec}", headers=theirs)
    ).status_code == 404
    assert (
        await client.patch(f"{API}/admin/marketplace/coupons/{cid}", json={}, headers=theirs)
    ).status_code == 404
    # A tenant admin's tenant_id parameter is ignored; their type can't hold another tenant's items.
    r = await client.get(f"{API}/admin/marketplace/types?tenant_id={type_id}", headers=theirs)
    assert r.json() == []
    their_type = await make_type(client, theirs)
    r = await client.patch(
        f"{API}/admin/marketplace/recommendations/{rec}", json={"type_id": their_type}, headers=mine
    )
    assert r.json()["error"]["code"] == "invalid_type"

    # Super admins pick the tenant they manage.
    names = [
        t["name"]
        for t in (
            await client.get(f"{API}/admin/marketplace/types?tenant_id={other.id}", headers=root)
        ).json()
    ]
    assert names == ["Monthly SIP picks"]
    assert (
        await client.get(f"{API}/admin/marketplace/recommendations/{rec}", headers=root)
    ).status_code == 200


async def test_sales_report(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    admin = auth(await login(client, "admin@example.com"))
    type_id = await make_type(client, admin)
    a = await make_rec(client, admin, type_id)
    b = await make_rec(client, admin, type_id, title="Gold ETF", list_price="199", price="199")
    await make_coupon(client, admin)

    for n, recs in enumerate([(a, b), (a,)]):
        user = await make_user(f"buyer{n}@example.com")
        me = auth(await login(client, f"buyer{n}@example.com"))
        await fund(client, admin, user.id, "1000")
        for rec in recs:
            await client.put(f"{API}/marketplace/cart/{rec}", headers=me)
        assert (await buy(client, me, "SAVE10" if n == 0 else None)).status_code == 201

    report = (await client.get(f"{API}/admin/sales", headers=admin)).json()
    k = report["kpis"]
    assert (Decimal(k["revenue"]), k["orders"], k["customers"], k["items_sold"]) == (
        Decimal("939.10"),
        2,
        2,
        3,
    )
    assert (Decimal(k["average_order"]), Decimal(k["coupon_discounts"])) == (
        Decimal("469.55"),
        Decimal("59.90"),
    )
    assert len(report["by_day"]) == 30
    assert report["by_day"][-1]["orders"] == 2
    top = report["by_recommendation"]
    assert [(r["title"], r["units"]) for r in top] == [("Large-cap index SIP", 2), ("Gold ETF", 1)]
    assert sum(Decimal(r["revenue"]) for r in top) == Decimal("939.10")

    orders = (await client.get(f"{API}/admin/sales/orders?q=buyer0", headers=admin)).json()
    assert (orders["total"], orders["items"][0]["items"], orders["items"][0]["coupon_code"]) == (
        1,
        2,
        "SAVE10",
    )

    past = (TODAY - timedelta(days=400)).isoformat()
    r = await client.get(f"{API}/admin/sales?start={past}", headers=admin)
    assert r.json()["error"]["code"] == "invalid_range"
