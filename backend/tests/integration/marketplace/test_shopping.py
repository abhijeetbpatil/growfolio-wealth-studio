from datetime import timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, CartItem, Order, Recommendation, WalletEntry
from app.platform.rbac import Role
from tests.helpers import auth, login, other_tenant
from tests.integration.marketplace.shop import API, TODAY, buy, fund, key, make_coupon, make_rec, make_type

Headers = dict[str, str]


@pytest.fixture
async def shop(client: AsyncClient, make_user) -> tuple[Headers, Headers, object, str, str]:  # type: ignore[no-untyped-def]
    """Admin, shopper, shopper's id, and two recommendations on sale (400 off 500, and 199)."""
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    user = await make_user("shopper@example.com")
    admin = auth(await login(client, "admin@example.com"))
    me = auth(await login(client, "shopper@example.com"))
    type_id = await make_type(client, admin)
    a = await make_rec(client, admin, type_id)
    b = await make_rec(
        client, admin, type_id, title="Gold ETF", category="commodities", list_price="199", price="199"
    )
    return admin, me, user.id, a, b


async def test_browse_lists_only_live_items_from_own_tenant(
    client: AsyncClient,
    session: AsyncSession,
    shop,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, _, a, _ = shop
    type_id = (await client.get(f"{API}/marketplace/types", headers=me)).json()[0]["id"]
    await make_rec(client, admin, type_id, title="Old pick", published_on=str(TODAY - timedelta(days=60)),
                   expires_on=str(TODAY - timedelta(days=1)))  # fmt: skip
    await make_rec(client, admin, type_id, title="Coming soon", published_on=str(TODAY + timedelta(days=2)))
    await make_rec(client, admin, type_id, title="Switched off", is_active=False)
    other = await other_tenant(session)
    foreign = await session.scalar(select(Recommendation).where(Recommendation.id == a))
    assert foreign is not None
    session.add(
        Recommendation(
            **{
                c.key: getattr(foreign, c.key)
                for c in Recommendation.__table__.columns
                if c.key not in ("id",)
            }
            | {"tenant_id": other.id, "title": "Other tenant pick"}
        )
    )
    await session.flush()

    page = (await client.get(f"{API}/marketplace/recommendations", headers=me)).json()
    assert sorted(i["title"] for i in page["items"]) == ["Gold ETF", "Large-cap index SIP"]
    assert all("research_notes" not in i and "instrument" not in i for i in page["items"])

    cheap = (
        await client.get(f"{API}/marketplace/recommendations?sort=price_asc&category=commodities", headers=me)
    ).json()
    assert [i["title"] for i in cheap["items"]] == ["Gold ETF"]
    assert (await client.get(f"{API}/marketplace/recommendations?q=GOLD", headers=me)).json()["total"] == 1


async def test_checkout_with_coupon(
    client: AsyncClient,
    session: AsyncSession,
    shop,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user_id, a, b = shop
    await make_coupon(client, admin)
    await fund(client, admin, user_id, "1000")

    detail = (await client.get(f"{API}/marketplace/recommendations/{a}", headers=me)).json()
    assert detail["premium"] is None and detail["purchased"] is False

    for rec in (a, b):
        assert (await client.put(f"{API}/marketplace/cart/{rec}", headers=me)).status_code == 204
    cart = (await client.get(f"{API}/marketplace/cart?coupon=save10", headers=me)).json()

    def money(*keys: str) -> tuple[Decimal, ...]:
        return tuple(Decimal(cart[k]) for k in keys)

    assert money("list_total", "savings", "subtotal") == (699, 100, 599)
    assert cart["coupon"] == {"code": "SAVE10", "percent_off": 10, "discount": "59.90"}
    assert money("total", "wallet_balance", "shortfall") == (Decimal("539.10"), 1000, 0)
    assert sum(Decimal(i["paid"]) for i in cart["items"]) == Decimal("539.10")

    stale = await client.post(
        f"{API}/marketplace/checkout",
        json={"coupon_code": "SAVE10", "expected_total": "599"},
        headers=me | key(),
    )
    assert stale.status_code == 409
    assert stale.json()["error"] == stale.json()["error"] | {
        "code": "price_changed",
        "details": {"total": "539.10"},
    }

    idem = key()
    r = await client.post(
        f"{API}/marketplace/checkout",
        json={"coupon_code": "save10", "expected_total": "539.10"},
        headers=me | idem,
    )
    assert r.status_code == 201, r.text
    order = r.json()
    assert (order["total"], order["coupon_code"], len(order["items"])) == ("539.10", "SAVE10", 2)

    replay = await client.post(
        f"{API}/marketplace/checkout",
        json={"coupon_code": "SAVE10", "expected_total": "539.10"},
        headers=me | idem,
    )
    assert replay.json()["id"] == order["id"]

    wallet = (await client.get(f"{API}/wallet", headers=me)).json()
    assert (wallet["balance"], wallet["entry_count"]) == ("460.90", 2)
    assert (await client.get(f"{API}/marketplace/cart", headers=me)).json()["items"] == []
    purchases = (await client.get(f"{API}/marketplace/purchases", headers=me)).json()
    assert [p["reference"] for p in purchases["items"]] == [order["reference"]]

    detail = (await client.get(f"{API}/marketplace/recommendations/{a}", headers=me)).json()
    assert detail["purchased"] is True
    assert detail["premium"]["instrument"] == "Nifty 50 Index Fund - Direct Growth"
    assert (await client.put(f"{API}/marketplace/cart/{a}", headers=me)).status_code == 409
    assert await session.scalar(select(func.count()).select_from(Order)) == 1
    assert await session.scalar(select(AuditLog.id).where(AuditLog.action == "marketplace.order_placed"))


async def test_buyers_keep_access_after_expiry(
    client: AsyncClient,
    session: AsyncSession,
    shop,  # type: ignore[no-untyped-def]
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user_id, a, _ = shop
    await fund(client, admin, user_id, "400")
    await client.put(f"{API}/marketplace/cart/{a}", headers=me)
    assert (await buy(client, me)).status_code == 201

    r = await client.patch(
        f"{API}/admin/marketplace/recommendations/{a}",
        json={"published_on": str(TODAY - timedelta(days=10)), "expires_on": str(TODAY - timedelta(days=1))},
        headers=admin,
    )
    assert r.status_code == 200, r.text
    detail = (await client.get(f"{API}/marketplace/recommendations/{a}", headers=me)).json()
    assert detail["expired"] is True and detail["premium"] is not None

    await make_user("late@example.com")
    late = auth(await login(client, "late@example.com"))
    assert (await client.get(f"{API}/marketplace/recommendations/{a}", headers=late)).status_code == 404
    assert (await client.put(f"{API}/marketplace/cart/{a}", headers=late)).status_code == 404


async def test_not_enough_balance_changes_nothing(
    client: AsyncClient,
    session: AsyncSession,
    shop,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user_id, a, b = shop
    await fund(client, admin, user_id, "500")
    for rec in (a, b):
        await client.put(f"{API}/marketplace/cart/{rec}", headers=me)
    cart = (await client.get(f"{API}/marketplace/cart", headers=me)).json()
    assert Decimal(cart["shortfall"]) == 99

    r = await buy(client, me)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "insufficient_funds"
    assert await session.scalar(select(func.count()).select_from(Order)) == 0
    assert await session.scalar(select(func.count()).select_from(CartItem)) == 2
    assert (await client.get(f"{API}/wallet", headers=me)).json()["balance"] == "500.00"


async def test_coupon_rules(
    client: AsyncClient,
    shop,  # type: ignore[no-untyped-def]
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, user_id, a, b = shop
    await make_coupon(client, admin, code="ONCE", max_uses=1)
    await make_coupon(client, admin, code="VIP", allowed_emails=["Shopper@Example.com"])
    await make_coupon(client, admin, code="OLD", expires_on=str(TODAY - timedelta(days=1)))
    await make_user("friend@example.com")
    friend_user = await make_user("friend2@example.com")
    friend = auth(await login(client, "friend2@example.com"))

    async def error(h: Headers, code: str) -> str | None:
        return (await client.get(f"{API}/marketplace/cart?coupon={code}", headers=h)).json()["coupon_error"]  # type: ignore[no-any-return]

    assert await error(me, "NOPE") == "This coupon code isn't valid"
    assert await error(me, "OLD") == "This coupon has expired"
    assert await error(me, "VIP") is None
    assert await error(friend, "VIP") == "This coupon code isn't valid"

    await fund(client, admin, user_id, "1000")
    await fund(client, admin, friend_user.id, "1000")
    await client.put(f"{API}/marketplace/cart/{a}", headers=me)
    assert (await buy(client, me, "ONCE")).status_code == 201
    await client.put(f"{API}/marketplace/cart/{b}", headers=me)
    assert await error(me, "ONCE") == "You've already used this coupon"
    assert await error(friend, "ONCE") == "This coupon has been fully used"

    await client.put(f"{API}/marketplace/cart/{a}", headers=friend)
    r = await client.post(
        f"{API}/marketplace/checkout",
        json={"coupon_code": "ONCE", "expected_total": "400"},
        headers=friend | key(),
    )
    assert (r.status_code, r.json()["error"]["code"]) == (400, "coupon_invalid")


async def test_free_order_moves_no_money(
    client: AsyncClient,
    session: AsyncSession,
    shop,  # type: ignore[no-untyped-def]
) -> None:
    admin, me, _, a, _ = shop
    await make_coupon(client, admin, code="FREE", percent_off=100)
    await client.put(f"{API}/marketplace/cart/{a}", headers=me)
    r = await buy(client, me, "FREE")
    assert r.status_code == 201, r.text
    assert r.json()["total"] == "0.00"
    assert await session.scalar(select(func.count()).select_from(WalletEntry)) == 0


async def test_empty_cart_and_cart_isolation(
    client: AsyncClient,
    shop,  # type: ignore[no-untyped-def]
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    _, me, _, a, _ = shop
    r = await client.post(f"{API}/marketplace/checkout", json={"expected_total": "0"}, headers=me | key())
    assert r.json()["error"]["code"] == "cart_empty"
    assert (
        await client.post(f"{API}/marketplace/checkout", json={"expected_total": "0"}, headers=me)
    ).status_code == 422

    await client.put(f"{API}/marketplace/cart/{a}", headers=me)
    await make_user("neighbour@example.com")
    them = auth(await login(client, "neighbour@example.com"))
    assert (await client.get(f"{API}/marketplace/cart", headers=them)).json()["items"] == []
    await client.delete(f"{API}/marketplace/cart/{a}", headers=them)
    assert len((await client.get(f"{API}/marketplace/cart", headers=me)).json()["items"]) == 1
    await client.delete(f"{API}/marketplace/cart", headers=me)
    assert (await client.get(f"{API}/marketplace/cart", headers=me)).json()["items"] == []
