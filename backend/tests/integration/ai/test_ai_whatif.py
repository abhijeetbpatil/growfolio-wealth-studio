"""Phase 13: what-if (C3) on a goal, a tax year and a calculator, and the copilot's compare_scenario tool.
The model is mocked through LiteLLM (ai_on): it only names changes; the figures come from Python."""

import json
from decimal import Decimal
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIEvent, AIProposal, AIUsage, AuditLog, User, Wallet
from app.modules.ai.application import copilot
from app.modules.tax_planner.application.service import today as tax_today
from app.modules.tax_planner.domain.rules import current_year
from app.platform.deps import as_current
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock

API = "/api/v1"
GOAL = {
    "goal_type": "retirement",
    "name": "Retire at 55",
    "target_amount": "50000000",
    "current_amount": "3000000",
    "monthly_contribution": "25000",
    "target_date": "2041-06-01",
}


def _variant(label: str, *changes: tuple[str, str, str]) -> dict[str, Any]:
    return {"label": label, "changes": [{"field": f, "value": v, "mode": m} for f, v, m in changes]}


async def _member(client: AsyncClient, session: AsyncSession, make_user, email: str) -> tuple[User, dict]:  # type: ignore[no-untyped-def]
    user = await make_user(email)
    await fund(session, user, 10)
    h = auth(await login(client, email))
    assert (await client.patch(f"{API}/profile", headers=h, json={"birth_year": 1986})).status_code == 200
    return user, h


async def _goal(client: AsyncClient, h: dict) -> dict[str, Any]:
    r = await client.post(f"{API}/goals", headers=h, json=GOAL)
    assert r.status_code == 201, r.text
    out: dict[str, Any] = r.json()
    return out


async def _what_if(client: AsyncClient, h: dict, subject: dict, question: str) -> dict[str, Any]:
    r = await client.post(f"{API}/ai/what-if", headers=h, json={"subject": subject, "question": question})
    assert r.status_code == 200, r.text
    out: dict[str, Any] = r.json()
    return out


def _figures(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {f["label"]: f for f in rows}


async def test_goal_what_if_runs_the_projection_and_suggests_the_change(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user, "whatif@example.com")
    g = await _goal(client, h)
    ai_on({"variants": [_variant("Retire at 57", ("target_age", "57", "set"))], "clarify": None})
    out = await _what_if(client, h, {"kind": "goal", "id": g["id"]}, "What if I retire at 57?")

    assert out["feature"] == "whatif.goal" and Decimal(out["charged_inr"]) == 2
    now = _figures(out["baseline"])
    assert Decimal(now["Shortfall"]["value"]) == Decimal(g["shortfall"])  # the same figure the page shows
    [v] = out["variants"]
    assert v["label"] == "Retire at 57"
    assert v["changes"] == [
        {
            "field": "target_age",
            "label": "Your age at the target date",
            "before": "55",
            "after": "57",
            "kind": "years",
        }
    ]
    after = _figures(v["figures"])
    assert after["Target date"]["value"] == "2043-06-01"
    assert Decimal(after["Months left"]["change"]) == 24
    assert Decimal(after["Shortfall"]["value"]) < Decimal(g["shortfall"])
    assert Decimal(after["Shortfall"]["change"]) < 0
    assert v["figures"][0]["label"] == "Shortfall"

    # Nothing changed yet: the scenario comes as a suggestion to confirm.
    p = v["proposal"]
    assert (p["kind"], p["status"]) == ("goal.update", "pending")
    assert [(c["field"], c["before"], c["after"]) for c in p["changes"]] == [
        ("target_date", "2041-06-01", "2043-06-01")
    ]
    assert (await client.get(f"{API}/goals/{g['id']}", headers=h)).json()["target_date"] == "2041-06-01"
    row = await session.get(AIProposal, p["id"])
    assert row is not None and row.message_id is None

    r = await client.post(f"{API}/ai/proposals/{p['id']}/confirm", headers=h)
    assert r.status_code == 200, r.text
    assert (await client.get(f"{API}/goals/{g['id']}", headers=h)).json()["target_date"] == "2043-06-01"
    event = await session.scalar(
        select(AIEvent).where(AIEvent.user_id == user.id, AIEvent.event == "accepted")
    )
    assert event is not None and event.feature == "whatif.goal"

    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.whatif.compared"))
    assert log is not None and log.data == {"feature": "whatif.goal", "variants": 1, "dropped": 0}
    balance = await session.scalar(select(Wallet.balance).where(Wallet.user_id == user.id))
    assert balance == Decimal(8)


async def test_values_the_person_didnt_state_are_left_out(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    _, h = await _member(client, session, make_user, "whatif@example.com")
    g = await _goal(client, h)
    # The model worked out 30000 (25000 + 5k) itself, and invented a return.
    ai_on(
        {
            "variants": [
                _variant(
                    "Put in 5k more at 14%",
                    ("monthly_contribution", "30000", "set"),
                    ("expected_return_pct", "14", "set"),
                )
            ],
            "clarify": None,
        }
    )
    out = await _what_if(client, h, {"kind": "goal", "id": g["id"]}, "What if I put in 5k more a month?")
    assert out["variants"] == []
    assert out["dropped"] == [
        "Monthly contribution: 30000 isn't in your question",
        "Assumed yearly return: 14 isn't in your question",
    ]
    assert out["clarify"] == "Which figure would you like to change, and to what?"
    assert await session.scalar(select(AIProposal)) is None

    # The same question, answered properly: Python adds the 5k.
    ai_on({"variants": [_variant("5k more", ("monthly_contribution", "5000", "add"))], "clarify": None})
    out = await _what_if(client, h, {"kind": "goal", "id": g["id"]}, "What if I put in 5k more a month?")
    [v] = out["variants"]
    assert Decimal(v["changes"][0]["after"]) == 30000
    assert v["label"] == "5k more"


async def test_tax_what_if_reruns_the_engine(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    _, h = await _member(client, session, make_user, "whatif@example.com")
    code = current_year(tax_today()).code
    plan = {"regime": "old", "inputs": {"salary": "2400000", "basic_salary": "1000000", "sec_80c": "150000"}}
    assert (await client.put(f"{API}/tax/plans/{code}", headers=h, json=plan)).status_code == 200
    ai_on({"variants": [_variant("Add 50k NPS", ("sec_80ccd_1b", "50000", "add"))], "clarify": None})
    out = await _what_if(client, h, {"kind": "tax"}, "What if I add ₹50k to NPS?")

    assert out["title"] == f"Your tax for {code}"
    [v] = out["variants"]
    after = _figures(v["figures"])
    yours = "Tax under the old regime (yours)"
    assert v["figures"][0]["label"] == yours
    assert Decimal(after[yours]["change"]) < 0  # a 30% slab: the deduction saves tax
    assert after["Tax under the new regime"]["change"] is None  # NPS isn't deducted there
    assert Decimal(after["Deductions counted (old regime)"]["change"]) == 50000
    p = v["proposal"]
    assert p["kind"] == "tax_plan.save"
    assert [(c["field"], c["after"]) for c in p["changes"]] == [("sec_80ccd_1b", "50000")]


async def test_calculator_what_if_and_someone_elses_goal(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    _, h = await _member(client, session, make_user, "whatif@example.com")
    subject = {"kind": "calculator", "id": "emi", "inputs": {"loan_amount": "6400000"}}
    ai_on(
        {
            "variants": [
                _variant("At 9%", ("annual_rate_pct", "9", "set")),
                _variant("At 8%", ("annual_rate_pct", "8", "set")),
            ],
            "clarify": None,
        }
    )
    out = await _what_if(client, h, subject, "What if the rate is 9%, or 8%?")
    # Both rates were stated: each runs, in the order asked.
    assert [v["label"] for v in out["variants"]] == ["At 9%", "At 8%"]
    up, down = (v["figures"][0] for v in out["variants"])
    assert Decimal(up["change"]) > 0 > Decimal(down["change"])
    assert out["variants"][0]["proposal"]["kind"] == "plan.create"

    # Someone else's goal is "not found", and nothing is charged.
    _, other = await _member(client, session, make_user, "other@example.com")
    g = await _goal(client, other)
    usage_before = len((await session.scalars(select(AIUsage))).all())
    r = await client.post(
        f"{API}/ai/what-if",
        headers=h,
        json={"subject": {"kind": "goal", "id": g["id"]}, "question": "What if I retire at 57?"},
    )
    assert r.status_code == 404
    assert len((await session.scalars(select(AIUsage))).all()) == usage_before

    r = await client.post(
        f"{API}/ai/what-if", headers=h, json={"subject": {"kind": "portfolio"}, "question": "What if?"}
    )
    assert r.status_code == 422


async def test_copilot_compare_scenario_uses_only_what_the_message_states(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    user, h = await _member(client, session, make_user, "whatif@example.com")
    g = await _goal(client, h)
    me = await as_current(session, user)
    tools = {t.__name__: t for t in copilot.tools_for(session, me, [], "What if I retire at 57?")}

    out = json.loads(
        await tools["compare_scenario"](
            "goal",
            [{"field": "target_age", "value": 57}, {"field": "monthly_contribution", "value": 40000}],
            g["id"],
        )
    )
    assert out["changed"] == {"target_age": "57"}
    assert out["left_out"] == ["Monthly contribution: 40000 isn't in your question"]
    assert {f["label"]: f["value"] for f in out["what_if"]}["Target date"] == "2043-06-01"
    assert await session.scalar(select(AIProposal)) is None  # comparing proposes nothing

    bad = json.loads(await tools["compare_scenario"]("portfolio", []))
    assert bad == {"error": "subject must be goal or tax"}
