from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.modules.tax_planner.domain.rules import current_year
from tests.helpers import auth, login

FY = "2026-27"
PLAN = f"/api/v1/tax/plans/{FY}"


async def _headers(client: AsyncClient, make_user, email: str = "tax@example.com") -> dict[str, str]:  # type: ignore[no-untyped-def]
    await make_user(email)
    return auth(await login(client, email))


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/tax/years"),
        ("POST", "/api/v1/tax/compute"),
        ("GET", PLAN),
        ("PUT", PLAN),
        ("DELETE", PLAN),
    ],
)
async def test_tax_endpoints_require_auth(client: AsyncClient, method: str, path: str) -> None:
    assert (await client.request(method, path, json={})).status_code == 401


async def test_years(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    years = (await client.get("/api/v1/tax/years", headers=h)).json()
    assert [y["code"] for y in years] == ["2025-26", "2026-27"]
    assert [y["code"] for y in years if y["is_current"]] == [current_year(date.today()).code]
    assert years[1]["statute"] == "Income-tax Act, 2025"
    assert "Pune" in years[1]["hra_metro_cities"] and "Pune" not in years[0]["hra_metro_cities"]


async def test_compute_without_saving(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    r = await client.post(
        "/api/v1/tax/compute",
        headers=h,
        json={
            "financial_year": FY,
            "regime": "old",
            "inputs": {"salary": "1500000", "basic_salary": "750000"},
        },
    )
    assert r.status_code == 200, r.text
    rep = r.json()
    assert (rep["new"]["total_tax"], rep["old"]["total_tax"], rep["better"]) == ("97500", "257400", "new")
    assert rep["break_even_deductions"] == "544000"
    assert [x["key"] for x in rep["recommendations"]] == ["switch_regime", "employer_nps"]
    assert rep["new"]["marginal_rate_pct"] == "15.60"  # 15% slab plus cess


async def test_plan_suggested_from_profile_then_saved(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    h = await _headers(client, make_user)
    r = await client.patch(
        "/api/v1/profile",
        headers=h,
        json={"birth_year": 1962, "employment_type": "salaried", "monthly_income": "100000", "city": "Pune"},
    )
    assert r.status_code == 200, r.text

    suggested = (await client.get(PLAN, headers=h)).json()
    assert suggested["saved"] is False and suggested["updated_at"] is None
    i = suggested["inputs"]
    assert (i["age_group"], i["salary"], i["metro"], i["resident"]) == ("senior", "1200000", True, True)
    # Pune isn't a 50% HRA city until FY 2026-27.
    assert (await client.get("/api/v1/tax/plans/2025-26", headers=h)).json()["inputs"]["metro"] is False

    body = {"regime": "old", "inputs": {"salary": "1500000", "sec_80c": "150000", "tds": "50000"}}
    r = await client.put(PLAN, headers=h, json=body)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["saved"] is True and saved["regime"] == "old"
    # Old: 15L - 50k - 1.5L = 13L -> 1,12,500 + 90,000 + cess = 2,10,600. Less TDS, so advance tax applies.
    assert saved["report"]["old"]["total_tax"] == "210600"
    assert saved["report"]["advance_tax"]["liability"] == "160600"
    assert saved["report"]["advance_tax"]["required"] is True

    again = (await client.get(PLAN, headers=h)).json()
    assert again["inputs"]["sec_80c"] == "150000" and again["regime"] == "old"

    body["regime"] = "new"
    assert (await client.put(PLAN, headers=h, json=body)).json()["regime"] == "new"

    logs = list(await session.scalars(select(AuditLog).where(AuditLog.entity_type == "tax_plan")))
    assert sorted(log.action for log in logs) == ["tax_plan.created", "tax_plan.updated"]
    # Year and regime only, never incomes.
    assert all(set(log.data or {}) <= {"financial_year", "regime"} for log in logs)

    assert (await client.delete(PLAN, headers=h)).status_code == 204
    assert (await client.delete(PLAN, headers=h)).status_code == 404
    assert (await client.get(PLAN, headers=h)).json()["saved"] is False


async def test_validation(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    h = await _headers(client, make_user)
    assert (await client.get("/api/v1/tax/plans/2019-20", headers=h)).status_code == 404
    assert (await client.get("/api/v1/tax/plans/latest", headers=h)).status_code == 422

    r = await client.put(
        PLAN, headers=h, json={"regime": "new", "inputs": {"salary": "100", "basic_salary": "200"}}
    )
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["loc"] == ["body", "inputs", "basic_salary"]

    r = await client.put(PLAN, headers=h, json={"regime": "new", "inputs": {"salary": "-1"}})
    assert r.status_code == 422
    r = await client.put(PLAN, headers=h, json={"regime": "new", "inputs": {"bonus": "1"}})
    assert r.status_code == 422


async def test_users_cannot_see_each_others_plans(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    a = await _headers(client, make_user, "a@example.com")
    b = await _headers(client, make_user, "b@example.com")
    assert (
        await client.put(PLAN, headers=a, json={"regime": "old", "inputs": {"salary": "900000"}})
    ).status_code == 200

    theirs = (await client.get(PLAN, headers=b)).json()
    assert theirs["saved"] is False and theirs["inputs"]["salary"] == "0"
    assert (await client.delete(PLAN, headers=b)).status_code == 404
    assert (await client.get(PLAN, headers=a)).json()["saved"] is True
