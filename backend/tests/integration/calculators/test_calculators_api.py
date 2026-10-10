from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.modules.calculators.application import service
from tests.helpers import auth, login

SIP = {"monthly_investment": "10000", "annual_return_pct": 12, "years": 20}


async def _headers(client: AsyncClient, make_user, email: str = "calc@example.com") -> dict[str, str]:  # type: ignore[no-untyped-def]
    await make_user(email)
    return auth(await login(client, email))


async def test_catalogue_and_calculate(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    r = await client.get("/api/v1/calculators", headers=h)
    assert r.status_code == 200
    assert len(r.json()) == 33

    r = await client.post("/api/v1/calculators/sip", headers=h, json=SIP)
    assert r.status_code == 200, r.text
    metrics = {x["key"]: x for x in r.json()["metrics"]}
    assert metrics["maturity_value"]["value"] == "9991479.19"  # money leaves as a decimal string
    assert metrics["maturity_value"]["kind"] == "inr"
    assert r.json()["tables"][0]["rows"][0]["year"] == "1"


async def test_calculate_errors(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    r = await client.post("/api/v1/calculators/sip", headers=h, json={**SIP, "years": 0})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["loc"] == ["body", "years"]

    r = await client.post("/api/v1/calculators/sip", headers=h, json={**SIP, "unexpected": 1})
    assert r.status_code == 422

    broke = {
        "debts": [{"name": "Card", "balance": 100000, "annual_rate_pct": 36, "minimum_payment": 100}],
        "extra_monthly_payment": 0,
    }
    r = await client.post("/api/v1/calculators/debt-repayment", headers=h, json=broke)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "calculation_error"

    assert (await client.post("/api/v1/calculators/nope", headers=h, json={})).status_code == 404


async def test_calculators_require_auth(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/calculators")).status_code == 401
    assert (await client.post("/api/v1/calculators/sip", json=SIP)).status_code == 401


async def test_saved_plan_lifecycle(client: AsyncClient, session: AsyncSession, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    r = await client.post(
        "/api/v1/saved-plans",
        headers=h,
        json={"calculator": "sip", "name": "  Retirement SIP  ", "description": "Main plan", "inputs": SIP},
    )
    assert r.status_code == 201, r.text
    plan = r.json()
    assert plan["name"] == "Retirement SIP"
    assert plan["inputs"]["annual_step_up_pct"] == "0"  # defaults filled in and stored
    assert any(x["value"] == "9991479.19" for x in plan["result"]["metrics"])

    listed = (await client.get("/api/v1/saved-plans?calculator=sip", headers=h)).json()
    assert [p["id"] for p in listed] == [plan["id"]]
    assert (await client.get("/api/v1/saved-plans?calculator=emi", headers=h)).json() == []

    # Changing inputs recalculates on the server.
    r = await client.patch(
        f"/api/v1/saved-plans/{plan['id']}",
        headers=h,
        json={"name": "Bigger SIP", "inputs": {**SIP, "monthly_investment": 20000}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Bigger SIP"
    assert any(x["value"] == "19982958.38" for x in r.json()["result"]["metrics"])

    r = await client.patch(f"/api/v1/saved-plans/{plan['id']}", headers=h, json={"name": None})
    assert r.status_code == 400

    assert (await client.delete(f"/api/v1/saved-plans/{plan['id']}", headers=h)).status_code == 204
    assert (await client.get(f"/api/v1/saved-plans/{plan['id']}", headers=h)).status_code == 404

    actions = (await session.scalars(select(AuditLog.action).where(AuditLog.entity_id == plan["id"]))).all()
    assert sorted(actions) == [
        "plan.created",
        "plan.deleted",
        "plan.updated",
    ]  # the rejected rename leaves no trace


async def test_saved_plan_rejects_bad_input_and_client_results(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    bad = {"calculator": "sip", "name": "x", "inputs": {**SIP, "years": 99}}
    r = await client.post("/api/v1/saved-plans", headers=h, json=bad)
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["loc"] == ["body", "inputs", "years"]

    forged = {"calculator": "sip", "name": "x", "inputs": SIP, "result": {"metrics": []}}
    assert (await client.post("/api/v1/saved-plans", headers=h, json=forged)).status_code == 422

    unknown = {"calculator": "nope", "name": "x", "inputs": {}}
    assert (await client.post("/api/v1/saved-plans", headers=h, json=unknown)).status_code == 404


async def test_saved_plans_are_private(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    owner = await _headers(client, make_user, "owner@example.com")
    other = await _headers(client, make_user, "other@example.com")
    plan = (
        await client.post(
            "/api/v1/saved-plans", headers=owner, json={"calculator": "sip", "name": "Mine", "inputs": SIP}
        )
    ).json()

    assert (await client.get("/api/v1/saved-plans", headers=other)).json() == []
    for method in ("get", "delete"):
        assert (
            await getattr(client, method)(f"/api/v1/saved-plans/{plan['id']}", headers=other)
        ).status_code == 404
    r = await client.patch(f"/api/v1/saved-plans/{plan['id']}", headers=other, json={"name": "Stolen"})
    assert r.status_code == 404
    assert (await client.get(f"/api/v1/saved-plans/{plan['id']}", headers=owner)).json()["name"] == "Mine"


async def test_saved_plan_limit(client: AsyncClient, make_user, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(service, "MAX_PLANS_PER_USER", 1)
    h = await _headers(client, make_user)
    body = {"calculator": "tip", "name": "Dinner", "inputs": {}}
    assert (await client.post("/api/v1/saved-plans", headers=h, json=body)).status_code == 201
    assert (await client.post("/api/v1/saved-plans", headers=h, json=body)).status_code == 409
