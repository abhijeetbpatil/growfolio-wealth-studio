"""Staff AI features: blog and Smart Pick drafts, audit search and sales questions. The model is mocked
(ai_on); the sales tools are called directly, since a mocked model can't call them."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIEvent, AIUsage, AuditLog
from app.modules.ai.application import assist
from app.modules.ai.domain.compliance import MARKET_RISK
from app.platform.deps import as_current
from app.platform.identity.models import RolePermission
from app.platform.rbac import Permission, Role
from tests.helpers import auth, login, other_tenant
from tests.integration.ai.conftest import Mock
from tests.integration.marketplace.shop import TODAY, buy, fund, make_coupon, make_rec, make_type

API = "/api/v1/admin/ai"
POST = {"topic": "Starting your first SIP", "notes": "For salaried people in their 20s."}
PICK = {
    "kind": "gold",
    "instrument": "Gold ETF - Direct",
    "notes": "Expense ratio 0.5%. Tracks domestic gold prices. Good hedge for a 10% allocation.",
}
QUESTION = {"question": "What was revenue last month?"}


@pytest.mark.parametrize("path", ["blog-draft", "pick-draft", "audit-search", "sales-ask"])
async def test_staff_features_need_the_screen_and_the_ai_permission(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    path: str,
) -> None:
    body = {"blog-draft": POST, "pick-draft": PICK}.get(path, QUESTION)
    assert (await client.post(f"{API}/{path}", json=body)).status_code == 401
    await make_user("m@example.com")
    member = auth(await login(client, "m@example.com"))
    assert (await client.post(f"{API}/{path}", headers=member, json=body)).status_code == 403

    # A tenant admin whose role has lost the AI key keeps the screen but not the assistant.
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    ai_key = {
        "blog-draft": Permission.AI_CONTENT_DRAFT,
        "pick-draft": Permission.AI_PICKS_DRAFT,
        "audit-search": Permission.AI_AUDIT_SEARCH,
        "sales-ask": Permission.AI_SALES_ASK,
    }[path]
    await session.execute(
        delete(RolePermission).where(
            RolePermission.role_key == Role.TENANT_ADMIN, RolePermission.permission == ai_key
        )
    )
    ai_on({})
    r = await client.post(f"{API}/{path}", headers=auth(await login(client, "ta@example.com")), json=body)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "ai_no_permission")
    event = await session.scalar(select(AIEvent))
    assert event is not None and (event.event, event.reason) == ("blocked", "no_permission")


async def test_blog_draft_comes_with_compliance_findings(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    ta = auth(await login(client, "ta@example.com"))
    draft = {
        "title": "Your first SIP",
        "summary": "A SIP puts a fixed amount into a mutual fund every month.",
        "body": "## Why a SIP\nGuaranteed returns over the long run.",
        "tags": ["sip", "beginners"],
        "claims_to_verify": [],
    }
    ai_on(draft)
    r = await client.post(f"{API}/blog-draft", headers=ta, json=POST)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["draft"]["title"] == "Your first SIP" and out["charged_inr"] == "0"
    assert [f["code"] for f in out["findings"]] == ["language_promise", "missing_disclaimer"]
    usage = await session.get(AIUsage, out["usage_id"])
    assert usage is not None and (usage.feature, usage.purpose, usage.ok) == (
        "admin.blog.draft",
        "draft",
        True,
    )
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.blog.drafted"))
    assert log is not None and log.data == {"findings": ["language_promise", "missing_disclaimer"]}

    ai_on(draft | {"body": f"## Why a SIP\nReturns vary with markets.\n\n{MARKET_RISK}"})
    assert (await client.post(f"{API}/blog-draft", headers=ta, json=POST)).json()["findings"] == []

    # Output that doesn't fit the schema is free and says so.
    ai_on({"title": "Only a title"})
    r = await client.post(f"{API}/blog-draft", headers=ta, json=POST)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")
    bad = await session.scalar(select(AIUsage).where(AIUsage.ok.is_(False)))
    assert bad is not None and (bad.error_code, bad.charge_inr) == ("bad_output", 0)

    r = await client.post(f"{API}/blog-draft", headers=ta, json={"topic": "SIP", "extra": 1})
    assert r.status_code == 422


async def test_pick_draft_flags_figures_not_in_the_notes(
    client: AsyncClient,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    ta = auth(await login(client, "ta@example.com"))
    ai_on(
        {
            "title": "Gold as a hedge",
            "summary": "A low-cost way to hold gold.",
            "thesis": "Expense ratio 0.5% and returns of 18% a year.",
            "risks": [],
            "exit_plan": "Review when gold passes 10% of the portfolio.",
            "horizon": "3 to 5 years",
            "claims_to_verify": ["Expense ratio 0.5%"],
        }
    )
    r = await client.post(f"{API}/pick-draft", headers=ta, json=PICK)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["unverified"] == ["18"]
    assert [f["code"] for f in out["findings"]] == ["missing_risks"]
    assert (
        await client.post(f"{API}/pick-draft", headers=ta, json=PICK | {"notes": "short"})
    ).status_code == 422
    assert (
        await client.post(f"{API}/pick-draft", headers=ta, json=PICK | {"kind": "crypto"})
    ).status_code == 422


async def test_audit_search_returns_filters_that_the_log_accepts(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    ta = auth(await login(client, "ta@example.com"))
    # An action that exists only in another tenant isn't offered or accepted.
    elsewhere = await other_tenant(session)
    session.add(AuditLog(action="tenant.secret", tenant_id=elsewhere.id, data={}))
    await session.flush()
    known = (await client.get("/api/v1/admin/audit/actions", headers=ta)).json()
    assert known and "tenant.secret" not in known
    prefix = known[0].split(".")[0] + "."

    ai_on({"action": prefix, "actor": "[email]", "start": str(TODAY), "end": str(TODAY), "explanation": "x"})
    q = {"question": f"What did Ta@Example.com do today in {prefix}?"}
    r = await client.post(f"{API}/audit-search", headers=ta, json=q)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["filters"] == {
        "action": prefix,
        "actor": "Ta@Example.com",
        "start": str(TODAY),
        "end": str(TODAY),
    }
    assert out["dropped"] == []
    page = (await client.get("/api/v1/admin/audit", headers=ta, params=out["filters"])).json()
    assert page["total"] >= 1

    ai_on({"action": "tenant.secret", "actor": None, "start": None, "end": None, "explanation": "x"})
    out = (await client.post(f"{API}/audit-search", headers=ta, json=QUESTION)).json()
    assert out["filters"]["action"] is None and len(out["dropped"]) == 1


async def test_sales_tools_and_answers(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    admin_user = await make_user("ta@example.com", Role.TENANT_ADMIN)
    ta = auth(await login(client, "ta@example.com"))
    type_id = await make_type(client, ta)
    rec = await make_rec(client, ta, type_id)
    await make_coupon(client, ta)
    buyer = await make_user("buyer@example.com")
    me = auth(await login(client, "buyer@example.com"))
    await fund(client, ta, buyer.id, "1000")
    await client.put(f"/api/v1/marketplace/cart/{rec}", headers=me)
    assert (await buy(client, me, "SAVE10")).status_code == 201

    tools = {t.__name__: t for t in assist.sales_tools(session, await as_current(session, admin_user))}
    assert set(tools) == {"get_sales", "compare_sales"}  # release gate: read-only aggregates only
    day = str(TODAY)
    raw = await tools["get_sales"](day, day)
    assert "buyer@example.com" not in raw and "recommendation_id" not in raw
    sales = json.loads(raw)
    assert (Decimal(sales["kpis"]["revenue"]), sales["kpis"]["orders"]) == (Decimal("360.00"), 1)
    assert sales["by_recommendation"][0]["title"] == "Large-cap index SIP" and len(sales["by_day"]) == 1
    year_ago = str(TODAY - timedelta(days=200))
    assert "by_day" not in json.loads(await tools["get_sales"](year_ago, day))
    assert json.loads(await tools["get_sales"]("2020-01-01", day))["error"].startswith("Pick a range")
    assert "error" in json.loads(await tools["get_sales"]("yesterday", day))
    compared = json.loads(await tools["compare_sales"](year_ago, year_ago, day, day))
    assert compared["revenue"] == {"first": "0", "second": "360.00", "change": "360.00", "change_pct": None}

    ai_on({"answer": "Revenue was 360.00 from 1 order, up 45% on last month.", "follow_ups": ["By pick?"]})
    r = await client.post(f"{API}/sales-ask", headers=ta, json=QUESTION)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["follow_ups"] == ["By pick?"]
    assert out["unverified"] == ["360.00", "45"]  # the mocked model called no tools, so nothing is grounded
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.sales.answered"))
    assert log is not None and log.data == {"tools": [], "unverified": 2}
