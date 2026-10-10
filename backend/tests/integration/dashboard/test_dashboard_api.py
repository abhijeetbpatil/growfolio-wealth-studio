from datetime import date, timedelta

from httpx import AsyncClient

from tests.helpers import auth, login

TODAY = date.today()


async def _headers(client: AsyncClient, make_user, email: str) -> dict[str, str]:  # type: ignore[no-untyped-def]
    await make_user(email)
    return auth(await login(client, email))


async def test_dashboard_requires_auth(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/dashboard")).status_code == 401


async def test_new_user_dashboard_is_empty_not_broken(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user, "fresh@example.com")
    r = await client.get("/api/v1/dashboard", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["first_name"] == "Test"
    assert d["net_worth"] == {
        "assets": "0",
        "liabilities": "0",
        "net_worth": "0",
        "change": None,
        "change_since": None,
    }
    assert d["cash_flow"]["savings_rate_pct"] is None
    assert d["cash_flow"]["emergency_months"] is None
    assert d["portfolio"]["holdings"] == 0
    assert d["goals"] == {"total": 0, "on_track": 0, "top": []}
    assert [c["status"] for c in d["insurance"]["cover"]] == ["no_target", "none"]
    assert d["tax"]["saved"] is False


async def test_dashboard_aggregates_each_tracker(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user, "agg@example.com")
    other = await _headers(client, make_user, "other@example.com")
    await client.patch(
        "/api/v1/profile",
        headers=h,
        json={"monthly_income": "150000", "monthly_expenses": "90000", "employment_type": "salaried"},
    )
    for body in (
        {"category": "cash", "name": "Savings", "amount": "450000"},
        {"category": "real_estate", "name": "Flat", "amount": "6000000"},
        {"category": "home_loan", "name": "Home loan", "amount": "2500000"},
    ):
        assert (await client.post("/api/v1/net-worth/items", headers=h, json=body)).status_code == 201
    await client.post(
        "/api/v1/portfolio/holdings",
        headers=h,
        json={
            "asset_type": "mutual_fund",
            "name": "Index fund",
            "amount_invested": "100000",
            "current_value": "125000",
            "purchase_date": str(TODAY - timedelta(days=400)),
        },
    )
    for name, priority in (("Car", "low"), ("Retirement", "high")):
        await client.post(
            "/api/v1/goals",
            headers=h,
            json={
                "goal_type": "other",
                "name": name,
                "priority": priority,
                "target_amount": "1000000",
                "target_date": str(TODAY + timedelta(days=3650)),
            },
        )

    d = (await client.get("/api/v1/dashboard", headers=h)).json()
    assert d["net_worth"]["net_worth"] == "4075000.00"  # 4.5L + 60L + 1.25L portfolio - 25L
    assert d["cash_flow"]["monthly_surplus"] == "60000.00"
    assert d["cash_flow"]["savings_rate_pct"] == "40"
    assert d["cash_flow"]["liquid_savings"] == "450000.00"
    assert d["cash_flow"]["emergency_months"] == "5"
    assert (d["portfolio"]["holdings"], d["portfolio"]["gain"]) == (1, "25000.00")
    assert [g["name"] for g in d["goals"]["top"]] == ["Retirement", "Car"]  # priority first
    assert d["tax"]["total_tax"] != "0"  # suggested from the salaried profile

    # Nobody else's figures leak in.
    o = (await client.get("/api/v1/dashboard", headers=other)).json()
    assert (o["net_worth"]["net_worth"], o["portfolio"]["holdings"], o["goals"]["total"]) == ("0", 0, 0)
