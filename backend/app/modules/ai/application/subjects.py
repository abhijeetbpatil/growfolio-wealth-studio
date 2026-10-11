"""What a page is showing, loaded on the server for the person asking: the record, its figures and the
drivers behind them. Explain (C1) narrates these; ask in context (C2) hands them to the copilot.

Nothing here trusts figures from the browser. A goal or tax year is re-read through its own service (which
checks ownership: another person's goal is 404), and a calculator result is re-run from its inputs."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.domain.explain import Driver, DriverKind, Totals, net_worth_change
from app.modules.ai.domain.guardrails import scrub
from app.modules.ai.schemas.explain import SubjectIn
from app.modules.calculators.application.registry import field_specs
from app.modules.calculators.application.service import calculator, run_raw
from app.modules.marketplace.application import catalog
from app.modules.profile.application.service import get_profile
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.rules import current_year
from app.modules.wealth.application import goals, insurance, networth, portfolio
from app.modules.wealth.application.common import today
from app.modules.wealth.infrastructure.models import Holding, NetWorthItem, NetWorthSnapshot
from app.platform.deps import CurrentUser
from app.shared.errors import NotFound

COMPARE_DAYS = 30
"""Net worth is explained against the last snapshot at least this old."""
TOP_HOLDINGS = 10
POLICY_FIELDS = {"policy_type", "sum_insured", "annual_premium", "renewal_status", "days_to_renewal"}
UNIT_KINDS: dict[str, DriverKind] = {"inr": "inr", "pct": "pct", "years": "years", "months": "months"}
REGIME_FIELDS = {"gross_income", "deductions", "total_income", "effective_rate_pct"}


@dataclass
class Facts:
    ref: str
    """Identifies the subject for caching, e.g. "goal:<id>" or "tax:2026-27"."""
    title: str
    drivers: list[Driver]
    data: dict[str, Any] = field(default_factory=dict)

    def for_model(self) -> dict[str, Any]:
        return {
            "subject": self.title,
            "drivers": [{"label": d.label, "value": d.value} for d in self.drivers],
            **self.data,
        }


def _json(m: BaseModel, **kw: Any) -> dict[str, Any]:
    return m.model_dump(mode="json", **kw)


async def _net_worth(session: AsyncSession, user: CurrentUser) -> Facts:
    nw = await networth.get_net_worth(session, user)
    now = Totals(nw.assets, nw.liabilities)
    snaps = NetWorthSnapshot.user_id == user.id
    then = await session.scalar(
        select(NetWorthSnapshot)
        .where(snaps, NetWorthSnapshot.as_of <= today() - timedelta(days=COMPARE_DAYS))
        .order_by(NetWorthSnapshot.as_of.desc())
        .limit(1)
    ) or await session.scalar(
        select(NetWorthSnapshot)
        .where(snaps, NetWorthSnapshot.as_of < today())
        .order_by(NetWorthSnapshot.as_of)
        .limit(1)
    )
    data: dict[str, Any] = {
        "breakdown": [_json(b) for b in nw.breakdown],
        "debt_ratio_pct": nw.debt_ratio_pct,
    }
    if then is None:
        drivers = [Driver("Net worth now", now.net_worth)]
        data["history"] = "No earlier month to compare with yet."
        return Facts("net_worth", "Your net worth", drivers, data)

    since = datetime.combine(then.as_of, time(), tzinfo=UTC)
    changed: list[dict[str, Any]] = []
    for row in await session.scalars(
        select(NetWorthItem).where(NetWorthItem.user_id == user.id, NetWorthItem.updated_at >= since)
    ):
        changed.append(
            {
                "name": scrub(row.name),
                "category": row.category,
                "amount": row.amount,
                "change": "added" if row.created_at >= since else "updated",
            }
        )
    for h in await session.scalars(
        select(Holding).where(Holding.user_id == user.id, Holding.updated_at >= since)
    ):
        changed.append(
            {
                "name": scrub(h.name),
                "category": f"investment ({h.asset_type})",
                "amount": h.current_value,
                "change": "added" if h.created_at >= since else "updated",
            }
        )
    data["changed_since"] = changed
    drivers = net_worth_change(Totals(then.assets, then.liabilities), now, then.as_of)
    return Facts("net_worth", "Your net worth", drivers, data)


async def _portfolio(session: AsyncSession, user: CurrentUser) -> Facts:
    pf = await portfolio.get_portfolio(session, user)
    profile = await get_profile(session, user.id)
    drivers = [
        Driver("Invested", pf.invested),
        Driver("Current value", pf.current_value),
        Driver("Gain or loss", pf.gain),
    ]
    if pf.gain_pct is not None:
        drivers.append(Driver("Gain or loss %", pf.gain_pct, "pct"))
    if pf.xirr_pct is not None:
        drivers.append(Driver("XIRR (yearly return)", pf.xirr_pct, "pct"))
    if pf.equity_pct is not None:
        drivers.append(Driver("Share in equity", pf.equity_pct, "pct"))
    data = {
        "risk_appetite": profile.risk_appetite,
        "allocation": [_json(a) for a in pf.allocation],
        "observations": [{"title": i.title, "message": i.message} for i in pf.insights],
        "largest_holdings": [
            {"name": scrub(h.name), **_json(h, include={"asset_type", "current_value", "gain", "gain_pct"})}
            for h in pf.holdings[:TOP_HOLDINGS]
        ],
        "holdings_count": len(pf.holdings),
    }
    return Facts("portfolio", "Your portfolio", drivers, data)


async def _goal(session: AsyncSession, user: CurrentUser, goal_id: uuid.UUID) -> Facts:
    g = await goals.get_goal(session, user, goal_id)
    drivers = [
        Driver("Target", g.target_amount),
        Driver("Target date", g.target_date.isoformat(), "date"),
        Driver("Saved so far", g.current_amount),
        Driver("Monthly contribution", g.monthly_contribution),
        Driver("Assumed yearly return", g.assumed_return_pct, "pct"),
        Driver("Months left", str(g.months_left), "months"),
        Driver("Projected value", g.projected_value),
        Driver("Shortfall", g.shortfall),
        Driver("Monthly amount needed", g.required_monthly),
    ]
    data = {
        "goal_type": g.goal_type,
        "status": g.status,
        "horizon": g.horizon,
        "progress_pct": g.progress_pct,
        "return_assumed_by_default": g.expected_return_pct is None,
    }
    return Facts(f"goal:{g.id}", scrub(g.name), drivers, data)


async def _insurance(session: AsyncSession, user: CurrentUser) -> Facts:
    ins = await insurance.get_insurance(session, user)
    drivers = [Driver("Yearly premium", ins.annual_premium)]
    for c in ins.cover:
        name = c.policy_type.value.replace("_", " ")
        drivers.append(Driver(f"{name.capitalize()} cover you have", c.existing))
        if c.recommended is not None:
            drivers.append(Driver(f"{name.capitalize()} cover suggested", c.recommended))
        if c.gap is not None:
            drivers.append(Driver(f"{name.capitalize()} cover gap", c.gap))
    data = {
        "cover": [_json(c, include={"policy_type", "status", "coverage_pct", "basis"}) for c in ins.cover],
        "policies": [_json(p, include=POLICY_FIELDS) for p in ins.policies],
    }
    return Facts("insurance", "Your insurance cover", drivers, data)


async def _tax(session: AsyncSession, user: CurrentUser, code: str | None) -> Facts:
    code = code or current_year(tax.today()).code
    plan = await tax.get_plan(session, user, code)
    r = plan.report
    drivers = [
        Driver("Financial year", code, "text"),
        Driver("Tax under the new regime", r.new.total_tax),
        Driver("Tax under the old regime", r.old.total_tax),
        Driver("Lower regime", r.better.value if r.better else "Same either way", "text"),
        Driver("Difference", r.difference),
        Driver("Deductions counted (old regime)", r.old.total_deductions),
    ]
    if r.break_even_deductions is not None:
        drivers.append(Driver("Deductions where the old regime wins", r.break_even_deductions))
    data = {
        "saved_plan": plan.saved,
        "chosen_regime": plan.regime,
        **{k: _json(getattr(r, k), include=REGIME_FIELDS) for k in ("new", "old")},
        "ways_to_pay_less": [_json(x, include={"title", "detail", "saving"}) for x in r.recommendations],
        "advance_tax": _json(r.advance_tax, include={"required", "reason", "balance"}),
    }
    return Facts(f"tax:{code}", f"Your tax for {code}", drivers, data)


def _calculator(key: str, raw: dict[str, Any]) -> Facts:
    c = calculator(key)
    inputs, result = run_raw(c, raw)
    values = inputs.model_dump(mode="json")
    drivers = [
        Driver(f.label, str(values[f.name]), UNIT_KINDS.get(f.unit or "", "number"))
        for f in field_specs(c.inputs)
        if f.type in ("number", "integer") and f.name in values
    ]
    data = {
        "what_it_does": c.summary,
        "inputs": values,
        "results": [{"label": m.label, "value": m.value} for m in result.metrics],
        "notes": result.notes,
    }
    return Facts(f"calculator:{c.key}", f"{c.name} calculator", drivers, data)


async def _pick(session: AsyncSession, user: CurrentUser, rec_id: uuid.UUID) -> Facts:
    """Only for someone who bought it: the research notes are paid content. Anyone else gets 404, the same
    as for a pick that isn't on sale."""
    d = await catalog.detail(session, user, rec_id)
    if d.premium is None:
        raise NotFound("Recommendation not found")
    drivers = [
        Driver("Suggested amount", d.suggested_amount),
        Driver("Holding period", d.tenure, "text"),
        Driver("Expected return (the analyst's estimate)", d.expected_return, "text"),
    ]
    data = {
        "kind": "Smart Pick (paid research the person bought)",
        "shelf": d.type_name,
        "category": d.category,
        "summary": scrub(d.summary),
        "instrument": scrub(d.premium.instrument),
        "research_notes": scrub(d.premium.research_notes),
        "published_on": d.published_on.isoformat(),
        "no_longer_sold": d.expired,
    }
    return Facts(f"pick:{d.id}", scrub(d.title), drivers, data)


async def load(session: AsyncSession, user: CurrentUser, s: SubjectIn) -> Facts:
    match s.kind:
        case "net_worth":
            return await _net_worth(session, user)
        case "portfolio":
            return await _portfolio(session, user)
        case "goal":
            try:
                goal_id = uuid.UUID(s.id or "")
            except ValueError:
                raise NotFound("Goal not found") from None
            return await _goal(session, user, goal_id)
        case "insurance":
            return await _insurance(session, user)
        case "tax":
            return await _tax(session, user, s.id)
        case "calculator":
            # Bad inputs raise the same 422 the calculator's own endpoint gives.
            return _calculator(s.id or "", s.inputs or {})
        case "pick":
            try:
                rec_id = uuid.UUID(s.id or "")
            except ValueError:
                raise NotFound("Recommendation not found") from None
            return await _pick(session, user, rec_id)
