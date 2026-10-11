"""Changes the copilot proposes (capability C6). The copilot's propose tools only draft: each draft is
validated with the module's own schema and, for updates, records the values it would replace. Nothing is
written until the person confirms; then the draft is re-validated and applied through the module's own
service, so its checks, limits and audit trail apply exactly as if they'd made the change themselves.

What may be proposed is fixed here: creating or updating goals, net-worth items and holdings, saving a
calculator plan and saving a tax plan. Never deletions, money movement, roles, purchases or profile edits."""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import scrub
from app.modules.ai.infrastructure.models import AIProposal, AIUsage
from app.modules.ai.schemas.proposals import ChangeOut, ProposalOut
from app.modules.calculators.application import service as calc
from app.modules.calculators.application.service import calculator, run_raw
from app.modules.calculators.schemas.plans import PlanCreate
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import Regime, current_year
from app.modules.tax_planner.schemas.tax import TaxPlanIn
from app.modules.wealth.application import goals, networth, portfolio
from app.modules.wealth.application.common import owned, today
from app.modules.wealth.infrastructure.models import Goal, Holding, NetWorthItem
from app.modules.wealth.schemas.goals import GoalCreate, GoalUpdate
from app.modules.wealth.schemas.networth import ItemCreate, ItemUpdate
from app.modules.wealth.schemas.portfolio import HoldingCreate, HoldingUpdate
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import AppError, Conflict, NotFound

FEATURE = FEATURES["copilot.chat"]
"""Proposals come with copilot answers (or what-if comparisons) and are charged with them."""
TTL = timedelta(days=7)
MAX_PER_ANSWER = 3

LINKS = {
    "goal": "/goals",
    "net_worth_item": "/net-worth",
    "holding": "/portfolio",
    "plan": "/plans",
    "tax_plan": "/tax",
}


Service = Callable[..., Awaitable[Any]]


@dataclass(frozen=True)
class Create:
    schema: type[BaseModel]
    apply: Service


@dataclass(frozen=True)
class Update:
    model: type[Goal] | type[NetWorthItem] | type[Holding]
    schema: type[BaseModel]
    fields: frozenset[str]
    """What the copilot may change; everything else stays as the person set it."""
    noun: str
    apply: Service


CREATES = {
    "goal.create": Create(GoalCreate, goals.create_goal),
    "net_worth_item.create": Create(ItemCreate, networth.create_item),
    "holding.create": Create(HoldingCreate, portfolio.create_holding),
    "plan.create": Create(PlanCreate, calc.create_plan),
}
UPDATES = {
    "goal.update": Update(
        Goal,
        GoalUpdate,
        frozenset({"target_amount", "target_date", "monthly_contribution"}),
        "Goal",
        goals.update_goal,
    ),
    "net_worth_item.update": Update(
        NetWorthItem, ItemUpdate, frozenset({"amount", "name"}), "Item", networth.update_item
    ),
    "holding.update": Update(
        Holding,
        HoldingUpdate,
        frozenset({"current_value", "amount_invested"}),
        "Holding",
        portfolio.update_holding,
    ),
}


@dataclass
class Draft:
    kind: str
    title: str
    payload: dict[str, Any]
    before: dict[str, Any] | None = None
    target_id: uuid.UUID | None = None
    target: str | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _future(iso: str) -> None:
    # The goal service checks this again on confirm; checking now lets the copilot correct itself.
    if date.fromisoformat(iso) <= today():
        raise AppError("The target date must be in the future")


# ---- Drafting (called by the copilot's tools; reads only) -------------------------------------


def draft_create(kind: str, values: dict[str, Any]) -> Draft:
    """Raises pydantic's ValidationError or AppError when the values wouldn't be accepted."""
    body = CREATES[kind].schema.model_validate(values)
    payload = body.model_dump(mode="json", exclude_none=True)
    if "name" in payload:
        payload["name"] = scrub(payload["name"])
    match kind:
        case "goal.create":
            _future(payload["target_date"])
            title = f"Add the goal {payload['name']}"
        case "net_worth_item.create":
            title = f"Add {payload['name']} to your net worth"
        case "holding.create":
            title = f"Add the holding {payload['name']}"
        case _:  # plan.create: re-run so a bad input is caught now, not on confirm
            c = calculator(payload["calculator"])
            inputs, _ = run_raw(c, payload["inputs"])
            payload["inputs"] = inputs.model_dump(mode="json")
            title = f"Save a {c.name} plan: {payload['name']}"
    return Draft(kind, title, payload)


async def draft_update(
    session: AsyncSession, user: CurrentUser, kind: str, target_id: uuid.UUID, values: dict[str, Any]
) -> Draft:
    u = UPDATES[kind]
    values = {k: v for k, v in values.items() if v is not None}
    if not values:
        raise AppError("Nothing to change")
    if extra := set(values) - u.fields:
        raise AppError(
            f"Only {', '.join(sorted(u.fields))} can be changed here, not {', '.join(sorted(extra))}"
        )
    body = u.schema.model_validate(values)
    row = await owned(session, u.model, user, target_id, u.noun)  # someone else's record is "not found"
    payload = body.model_dump(mode="json", exclude_unset=True)
    if "name" in payload:
        payload["name"] = scrub(payload["name"])
    before = _values(u, row, payload)
    if u.schema.model_validate(before) == u.schema.model_validate(payload):
        raise AppError("Those are already the values")
    if kind == "goal.update" and "target_date" in payload:
        _future(payload["target_date"])
    return Draft(kind, f"Change {scrub(row.name)}", payload, before, row.id)


async def draft_tax(
    session: AsyncSession, user: CurrentUser, code: str, regime: str | None, changes: dict[str, Any]
) -> Draft:
    code = code or current_year(tax.today()).code
    if unknown := set(changes) - set(TaxInputs.model_fields):
        raise AppError(f"Unknown tax inputs: {', '.join(sorted(unknown))}")
    plan = await tax.get_plan(session, user, code)  # an unknown year raises
    new_regime = Regime(regime) if regime else plan.regime
    current = plan.inputs.model_dump(mode="json")
    merged = TaxInputs.model_validate({**current, **changes}).model_dump(mode="json")
    changes = {k: merged[k] for k in changes}
    if new_regime == plan.regime and all(current[k] == v for k, v in changes.items()):
        raise AppError("Those are already the values")
    before = {"regime": plan.regime.value, **{k: current[k] for k in changes}}
    payload = {"regime": new_regime.value, "changes": changes}
    return Draft("tax_plan.save", f"Save your tax plan for {code}", payload, before, target=code)


def _values(u: Update, row: Any, like: dict[str, Any]) -> dict[str, Any]:
    raw = {k: getattr(row, k) for k in like}
    return u.schema.model_validate(raw).model_dump(mode="json", exclude_unset=True)


async def save(
    session: AsyncSession,
    user: CurrentUser,
    drafts: list[Draft],
    message_id: uuid.UUID | None,
    usage_id: uuid.UUID,
) -> list[AIProposal]:
    """Stores the drafts from a successful answer, in the caller's transaction."""
    rows = [
        AIProposal(
            user_id=user.id,
            tenant_id=user.tenant_id,
            message_id=message_id,
            usage_id=usage_id,
            kind=d.kind,
            target_id=d.target_id,
            target=d.target,
            title=d.title[:200],
            payload=d.payload,
            before=d.before,
            status="pending",
            created_at=_now(),
        )
        for d in drafts[:MAX_PER_ANSWER]
    ]
    session.add_all(rows)
    await session.flush()
    return rows


# ---- Reading -----------------------------------------------------------------------------------


def _label(field: str) -> str:
    return field.replace("_", " ").capitalize()


def out(p: AIProposal) -> ProposalOut:
    if p.kind == "tax_plan.save":
        after = {"regime": p.payload["regime"], **p.payload["changes"]}
    else:
        after = {k: v for k, v in p.payload.items() if k != "inputs"}
        after |= p.payload.get("inputs", {})
    before = p.before or {}
    changes = [
        ChangeOut(field=k, label=_label(k), before=before.get(k), after=v)
        for k, v in after.items()
        if k not in before or before[k] != v
    ]
    return ProposalOut(
        id=p.id,
        kind=p.kind,
        title=p.title,
        status=p.status,
        changes=changes,
        link=LINKS[p.kind.split(".")[0]],
        result_id=p.result_id,
        created_at=p.created_at,
        expires_at=p.created_at + TTL,
    )


async def for_messages(
    session: AsyncSession, message_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[ProposalOut]]:
    found: dict[uuid.UUID, list[ProposalOut]] = {}
    if message_ids:
        rows = await session.scalars(
            select(AIProposal).where(AIProposal.message_id.in_(message_ids)).order_by(AIProposal.created_at)
        )
        for p in rows:
            if p.message_id:  # always, given the filter
                found.setdefault(p.message_id, []).append(out(p))
    return found


# ---- Confirming and rejecting -----------------------------------------------------------------


async def _feature(session: AsyncSession, p: AIProposal) -> str:
    """The feature whose answer suggested it, so acceptance is reported against the right one."""
    key = await session.scalar(select(AIUsage.feature).where(AIUsage.id == p.usage_id))
    return key or FEATURE.key


async def _pending(session: AsyncSession, user: CurrentUser, proposal_id: uuid.UUID) -> AIProposal:
    p = await session.get(AIProposal, proposal_id, with_for_update=True)
    if p is None or p.user_id != user.id:
        raise NotFound("Suggestion not found")
    if p.status != "pending":
        raise Conflict(f"This suggestion was already {p.status}.")
    return p


async def _now_values(session: AsyncSession, user: CurrentUser, p: AIProposal) -> dict[str, Any] | None:
    if p.kind == "tax_plan.save":
        plan = await tax.get_plan(session, user, p.target or "")
        current = plan.inputs.model_dump(mode="json")
        return {"regime": plan.regime.value, **{k: current[k] for k in p.payload["changes"]}}
    if u := UPDATES.get(p.kind):
        assert p.target_id is not None
        return _values(u, await owned(session, u.model, user, p.target_id, u.noun), p.payload)
    return None


async def _apply(session: AsyncSession, user: CurrentUser, p: AIProposal) -> uuid.UUID | None:
    """Runs the module's own service, which validates again, audits and commits."""
    if c := CREATES.get(p.kind):
        return (await c.apply(session, user, c.schema.model_validate(p.payload))).id  # type: ignore[no-any-return]
    if u := UPDATES.get(p.kind):
        body = u.schema.model_validate(p.payload)
        return (await u.apply(session, user, p.target_id, body)).id  # type: ignore[no-any-return]
    code = p.target or ""  # tax_plan.save: the changes go on top of the plan as it is now
    plan = await tax.get_plan(session, user, code)
    inputs = TaxInputs.model_validate({**plan.inputs.model_dump(mode="json"), **p.payload["changes"]})
    await tax.save_plan(session, user, code, TaxPlanIn(regime=Regime(p.payload["regime"]), inputs=inputs))
    return None


def _audit(session: AsyncSession, user: CurrentUser, p: AIProposal, action: str) -> None:
    # The kind only: what was changed is in the module's own audit entry, never amounts or names here.
    record(
        session,
        action,
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_proposal",
        entity_id=p.id,
        data={"kind": p.kind, "source": "ai"},
    )


async def confirm(session: AsyncSession, user: CurrentUser, proposal_id: uuid.UUID) -> ProposalOut:
    p = await _pending(session, user, proposal_id)
    if _now() - p.created_at > TTL:
        raise Conflict("This suggestion has expired. Ask again for a fresh one.")
    if p.before is not None and await _now_values(session, user, p) != p.before:
        p.status, p.decided_at = "stale", _now()
        _audit(session, user, p, "ai.proposal.stale")
        await session.commit()
        raise Conflict("This has changed since it was suggested. Ask again for a fresh suggestion.")

    # Recorded before the service runs: it commits, and these go in the same transaction as the change.
    p.status, p.decided_at = "accepted", _now()
    _audit(session, user, p, "ai.proposal.confirmed")
    await metering.event(session, user, await _feature(session, p), "accepted", ref_id=p.id)
    p.result_id = await _apply(session, user, p)
    await session.commit()
    return out(p)


async def reject(session: AsyncSession, user: CurrentUser, proposal_id: uuid.UUID) -> ProposalOut:
    p = await _pending(session, user, proposal_id)
    p.status, p.decided_at = "rejected", _now()
    _audit(session, user, p, "ai.proposal.rejected")
    await metering.event(session, user, await _feature(session, p), "rejected", ref_id=p.id)
    await session.commit()
    return out(p)
