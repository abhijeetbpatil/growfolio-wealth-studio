from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, NetWorthSnapshot
from tests.helpers import auth, login

TODAY = date.today()


async def _headers(client: AsyncClient, make_user, email: str = "wealth@example.com") -> dict[str, str]:  # type: ignore[no-untyped-def]
    await make_user(email)
    return auth(await login(client, email))


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/net-worth"),
        ("GET", "/api/v1/net-worth/history"),
        ("POST", "/api/v1/net-worth/items"),
        ("GET", "/api/v1/portfolio"),
        ("POST", "/api/v1/portfolio/holdings"),
        ("GET", "/api/v1/goals"),
        ("GET", "/api/v1/goals/templates"),
        ("GET", "/api/v1/insurance"),
        ("POST", "/api/v1/insurance/policies"),
    ],
)
async def test_wealth_endpoints_require_auth(client: AsyncClient, method: str, path: str) -> None:
    assert (await client.request(method, path, json={})).status_code == 401


# ---- Net worth -------------------------------------------------------------------------------


async def test_net_worth_items_portfolio_link_and_history(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    h = await _headers(client, make_user)
    empty = (await client.get("/api/v1/net-worth", headers=h)).json()
    assert (empty["net_worth"], empty["items"], empty["debt_ratio_pct"]) == ("0", [], None)

    r = await client.post(
        "/api/v1/net-worth/items",
        headers=h,
        json={"category": "cash", "name": "  Savings account ", "amount": "250000.50"},
    )
    assert r.status_code == 201, r.text
    cash = r.json()
    assert (cash["kind"], cash["name"], cash["amount"]) == ("asset", "Savings account", "250000.50")

    loan = (
        await client.post(
            "/api/v1/net-worth/items",
            headers=h,
            json={"category": "home_loan", "name": "Home loan", "amount": 1000000},
        )
    ).json()
    assert loan["kind"] == "liability"

    # Tracked holdings count as investments without being entered twice.
    r = await client.post(
        "/api/v1/portfolio/holdings",
        headers=h,
        json={
            "asset_type": "mutual_fund",
            "name": "Index fund",
            "amount_invested": 500000,
            "current_value": 900000,
            "purchase_date": "2022-04-01",
        },
    )
    assert r.status_code == 201, r.text

    nw = (await client.get("/api/v1/net-worth", headers=h)).json()
    assert (nw["assets"], nw["liabilities"], nw["net_worth"]) == ("1150000.50", "1000000.00", "150000.50")
    assert nw["portfolio_value"] == "900000.00"
    assert nw["breakdown"][0] == {"category": "home_loan", "kind": "liability", "amount": "1000000.00"}
    assert [i["name"] for i in nw["items"]] == ["Savings account", "Home loan"]  # assets first

    r = await client.patch(f"/api/v1/net-worth/items/{loan['id']}", headers=h, json={"amount": 800000})
    assert r.status_code == 200, r.text
    assert (await client.delete(f"/api/v1/net-worth/items/{cash['id']}", headers=h)).status_code == 204

    # One snapshot per day, always holding the latest totals.
    history = (await client.get("/api/v1/net-worth/history", headers=h)).json()
    assert history == [
        {
            "as_of": TODAY.isoformat(),
            "assets": "900000.00",
            "liabilities": "800000.00",
            "net_worth": "100000.00",
        }
    ]
    assert len((await session.scalars(select(NetWorthSnapshot))).all()) == 1

    actions = (
        await session.scalars(select(AuditLog.action).where(AuditLog.entity_type == "net_worth_item"))
    ).all()
    assert sorted(actions) == [
        "net_worth_item.created",
        "net_worth_item.created",
        "net_worth_item.deleted",
        "net_worth_item.updated",
    ]
    logged = (
        await session.scalars(select(AuditLog.data).where(AuditLog.action == "net_worth_item.updated"))
    ).one()
    assert logged == {"fields": ["amount"]}  # field names only, never the amounts


async def test_net_worth_item_validation(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    for bad in (
        {"category": "lottery", "name": "x", "amount": 1},
        {"category": "cash", "name": "", "amount": 1},
        {"category": "cash", "name": "x", "amount": -1},
        {"category": "cash", "name": "x", "amount": "1.001"},
        {"category": "cash", "name": "x", "amount": 1, "owner_id": "someone"},
    ):
        r = await client.post("/api/v1/net-worth/items", headers=h, json=bad)
        assert r.status_code == 422, bad

    item = (
        await client.post(
            "/api/v1/net-worth/items", headers=h, json={"category": "cash", "name": "x", "amount": 1}
        )
    ).json()
    r = await client.patch(f"/api/v1/net-worth/items/{item['id']}", headers=h, json={"amount": None})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_value"


# ---- Portfolio -------------------------------------------------------------------------------


async def test_portfolio_lifecycle(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    holding = {
        "asset_type": "stock",
        "name": "Bluechip Ltd",
        "amount_invested": "100000",
        "current_value": "121000",
        "purchase_date": (TODAY - timedelta(days=730)).isoformat(),
        "platform": "Zerodha",
    }
    r = await client.post("/api/v1/portfolio/holdings", headers=h, json=holding)
    assert r.status_code == 201, r.text
    created = r.json()
    assert (created["gain"], created["gain_pct"], created["cagr_pct"]) == ("21000.00", "21.00", "10.00")

    p = (await client.get("/api/v1/portfolio", headers=h)).json()
    assert (p["invested"], p["current_value"], p["gain_pct"], p["xirr_pct"]) == (
        "100000.00",
        "121000.00",
        "21.00",
        "10.00",
    )
    assert p["allocation"] == [{"asset_type": "stock", "value": "121000.00", "pct": "100.00", "count": 1}]
    assert [i["key"] for i in p["insights"]] == ["equity_heavy"]

    r = await client.patch(
        f"/api/v1/portfolio/holdings/{created['id']}",
        headers=h,
        json={"current_value": 90000, "platform": None},
    )
    assert r.status_code == 200, r.text
    assert (r.json()["gain"], r.json()["platform"]) == ("-10000.00", None)

    assert (await client.delete(f"/api/v1/portfolio/holdings/{created['id']}", headers=h)).status_code == 204
    assert (await client.get("/api/v1/portfolio", headers=h)).json()["holdings"] == []


async def test_holding_rejects_future_purchase(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    r = await client.post(
        "/api/v1/portfolio/holdings",
        headers=h,
        json={
            "asset_type": "gold",
            "name": "Coins",
            "amount_invested": 1,
            "current_value": 1,
            "purchase_date": (TODAY + timedelta(days=1)).isoformat(),
        },
    )
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["loc"] == ["body", "purchase_date"]


# ---- Goals -----------------------------------------------------------------------------------


async def test_goal_lifecycle_and_templates(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    templates = (await client.get("/api/v1/goals/templates", headers=h)).json()
    assert templates[0]["key"] == "emergency_fund"
    assert templates[0]["target_amount"] == "300000"

    # With expenses on the profile, the emergency fund template is sized to six months of them.
    await client.patch("/api/v1/profile", headers=h, json={"monthly_expenses": 40000})
    templates = (await client.get("/api/v1/goals/templates", headers=h)).json()
    assert templates[0]["target_amount"] == "240000.00"

    target = TODAY.replace(year=TODAY.year + 10, day=min(TODAY.day, 28))
    r = await client.post(
        "/api/v1/goals",
        headers=h,
        json={
            "goal_type": "child_education",
            "name": "College",
            "priority": "high",
            "target_amount": 2500000,
            "current_amount": 200000,
            "monthly_contribution": 5000,
            "target_date": target.isoformat(),
        },
    )
    assert r.status_code == 201, r.text
    goal = r.json()
    assert goal["horizon"] == "long"
    assert goal["assumed_return_pct"] == "12"
    assert goal["progress_pct"] == "8.00"
    assert goal["status"] == "behind"
    assert float(goal["required_monthly"]) > 5000

    r = await client.patch(
        f"/api/v1/goals/{goal['id']}", headers=h, json={"monthly_contribution": goal["required_monthly"]}
    )
    assert r.json()["status"] == "on_track"

    listed = (await client.get("/api/v1/goals", headers=h)).json()
    assert [g["id"] for g in listed] == [goal["id"]]
    assert (await client.delete(f"/api/v1/goals/{goal['id']}", headers=h)).status_code == 204
    assert (await client.get(f"/api/v1/goals/{goal['id']}", headers=h)).status_code == 404


async def test_goal_target_date_must_be_in_the_future(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    body = {"goal_type": "travel", "name": "Trip", "target_amount": 1000, "target_date": TODAY.isoformat()}
    r = await client.post("/api/v1/goals", headers=h, json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_target_date"
    r = await client.post("/api/v1/goals", headers=h, json={**body, "target_amount": 0})
    assert r.status_code == 422


# ---- Insurance -------------------------------------------------------------------------------


async def test_insurance_cover_and_renewals(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    await client.patch(
        "/api/v1/profile", headers=h, json={"monthly_income": 100000, "dependents": 2, "city": "Mumbai"}
    )
    r = await client.post(
        "/api/v1/insurance/policies",
        headers=h,
        json={
            "policy_type": "health",
            "insurer": "Star Health",
            "policy_number": "SH-123",
            "sum_insured": 1000000,
            "annual_premium": 24000,
            "start_date": (TODAY - timedelta(days=340)).isoformat(),
            "end_date": (TODAY + timedelta(days=25)).isoformat(),
            "members_covered": 3,
        },
    )
    assert r.status_code == 201, r.text
    policy = r.json()
    assert (policy["renewal_status"], policy["days_to_renewal"]) == ("due", 25)

    data = (await client.get("/api/v1/insurance", headers=h)).json()
    assert data["annual_premium"] == "24000.00"
    cover = {c["policy_type"]: c for c in data["cover"]}
    assert Decimal(cover["health"]["recommended"]) == 3000000
    assert Decimal(cover["health"]["gap"]) == 2000000
    assert cover["health"]["status"] == "gap"
    assert Decimal(cover["life"]["recommended"]) == 18000000
    assert cover["life"]["status"] == "none"
    assert cover["vehicle"]["status"] == "no_target"

    # The merged policy still has to end after it starts.
    r = await client.patch(
        f"/api/v1/insurance/policies/{policy['id']}",
        headers=h,
        json={"end_date": (TODAY - timedelta(days=400)).isoformat()},
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_dates"

    r = await client.post(
        "/api/v1/insurance/policies",
        headers=h,
        json={
            "policy_type": "life",
            "insurer": "LIC",
            "sum_insured": 1,
            "annual_premium": 0,
            "start_date": "2024-01-01",
            "end_date": "2023-01-01",
        },
    )
    assert r.status_code == 422


# ---- Isolation -------------------------------------------------------------------------------


async def test_users_cannot_see_or_change_each_others_records(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    owner = await _headers(client, make_user, "owner@example.com")
    other = await _headers(client, make_user, "other@example.com")
    future = (TODAY + timedelta(days=400)).isoformat()
    created = {
        "net-worth/items": await client.post(
            "/api/v1/net-worth/items", headers=owner, json={"category": "cash", "name": "x", "amount": 1}
        ),
        "portfolio/holdings": await client.post(
            "/api/v1/portfolio/holdings",
            headers=owner,
            json={
                "asset_type": "gold",
                "name": "x",
                "amount_invested": 1,
                "current_value": 1,
                "purchase_date": "2024-01-01",
            },
        ),
        "goals": await client.post(
            "/api/v1/goals",
            headers=owner,
            json={"goal_type": "car", "name": "x", "target_amount": 1, "target_date": future},
        ),
        "insurance/policies": await client.post(
            "/api/v1/insurance/policies",
            headers=owner,
            json={
                "policy_type": "life",
                "insurer": "x",
                "sum_insured": 1,
                "annual_premium": 0,
                "start_date": "2024-01-01",
            },
        ),
    }
    for path, r in created.items():
        assert r.status_code == 201, (path, r.text)
        url = f"/api/v1/{path}/{r.json()['id']}"
        assert (await client.patch(url, headers=other, json={"name": "mine"})).status_code in (404, 422)
        assert (await client.delete(url, headers=other)).status_code == 404
        assert (await client.delete(url, headers=owner)).status_code == 204

    assert (await client.get("/api/v1/net-worth", headers=other)).json()["items"] == []
    assert (await client.get("/api/v1/portfolio", headers=other)).json()["holdings"] == []
    assert (await client.get("/api/v1/goals", headers=other)).json() == []
    assert (await client.get("/api/v1/insurance", headers=other)).json()["policies"] == []
