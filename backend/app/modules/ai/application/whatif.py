"""What-if (capability C3): "what if I retire at 57?", "what if I add ₹50k to NPS?", "what if the rate is 9%".
The model only turns the question into changes (a field, a stated value, set or add). Python applies them
(domain/whatif.py), runs each scenario through the same code the page uses (the goal projection, the tax
engine, the calculator) and compares it with how things are now. Nothing is saved: each scenario comes with
a suggestion (C6) the person can confirm, which is re-validated and applied by the module's own service."""

import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering, proposals
from app.modules.ai.application.proposals import Draft
from app.modules.ai.application.routing import PREFILL, stated_numbers
from app.modules.ai.domain.explain import Driver
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, scrub, ungrounded
from app.modules.ai.domain.whatif import Change, Compared, Field, FieldKind, apply, compare, plus_years
from app.modules.ai.infrastructure import gateway
from app.modules.ai.schemas.explain import SubjectIn
from app.modules.ai.schemas.whatif import (
    FieldChangeOut,
    FigureOut,
    ScenarioDraft,
    ScenarioOut,
    WhatIfIn,
    WhatIfOut,
)
from app.modules.calculators.application.registry import field_specs
from app.modules.calculators.application.service import calculator, run_raw
from app.modules.profile.application.service import get_profile
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import current_year
from app.modules.wealth.application import goals
from app.modules.wealth.application.common import today
from app.modules.wealth.domain.goals import progress
from app.modules.wealth.schemas.goals import GoalUpdate
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rate_limit import hit
from app.shared.errors import AppError, NotFound

INSTRUCTIONS = [
    *RULES,
    "The person asks what would happen if something changed. Turn the question into scenarios: each one a "
    "short label and the changes to the listed fields that it makes. Use only the field names listed.",
    "Write each value as the person stated it, as a plain number: 80 lakh is 8000000, 50k is 50000, 9% is 9. "
    "Use mode add for more, extra or less (negative), and set for a new value. Never work a value out from "
    "others: for 'retire at 57' set the age field to 57; for 'two years later' add 2 to the date.",
    "Give one scenario, or one per option when the question compares several (at most three). If it doesn't "
    "say what to change, give no scenarios and ask one short question in clarify.",
    "Never estimate the results: the app works them out.",
]

Run = Callable[[dict[str, Any]], list[Driver]]
"""Works out the figures with these values changed; raises when the values aren't valid."""
Propose = Callable[[dict[str, Any], str], Awaitable[Draft]]


@dataclass
class Scenario:
    title: str
    fields: dict[str, Field]
    base: dict[str, Any]
    run: Run
    propose: Propose
    help: dict[str, str]
    """Field name -> what it means, for the model."""


def _fields(*fields: Field) -> dict[str, Field]:
    return {f.name: f for f in fields}


def _jsonable(values: dict[str, Any]) -> dict[str, Any]:
    return {k: str(v) if isinstance(v, Decimal) else v for k, v in values.items()}


# ---- Goals ------------------------------------------------------------------------------------

GOAL_FIELDS = _fields(
    Field("target_amount", "Target", "inr"),
    Field("target_date", "Target date", "date"),
    Field("target_age", "Your age at the target date", "years"),
    Field("monthly_contribution", "Monthly contribution", "inr"),
    Field("current_amount", "Saved so far", "inr"),
    Field("expected_return_pct", "Assumed yearly return", "pct"),
)
GOAL_SAVES = {"target_amount", "target_date", "monthly_contribution"}
"""What a goal-change suggestion may set (proposals.UPDATES); other scenarios are compared, not saved."""


async def _goal(session: AsyncSession, user: CurrentUser, goal_id: uuid.UUID) -> Scenario:
    g = await goals.get_goal(session, user, goal_id)  # someone else's goal is 404
    birth_year = (await get_profile(session, user.id)).birth_year
    base: dict[str, Any] = {
        "target_amount": g.target_amount,
        "target_date": g.target_date.isoformat(),
        "monthly_contribution": g.monthly_contribution,
        "current_amount": g.current_amount,
        "expected_return_pct": g.assumed_return_pct,
    }
    if birth_year:
        base["target_age"] = Decimal(g.target_date.year - birth_year)

    def values(changed: dict[str, Any]) -> dict[str, Any]:
        v = {**base, **changed}
        if "target_age" in changed:
            age = changed["target_age"]
            if not birth_year:
                raise AppError("Add your birth year to your profile to plan by age")
            if age != age.to_integral_value():
                raise AppError("Give the age in whole years")
            v["target_date"] = plus_years(
                g.target_date, birth_year + int(age) - g.target_date.year
            ).isoformat()
        v.pop("target_age", None)
        return v

    def run(changed: dict[str, Any]) -> list[Driver]:
        v = values(changed)
        if "expected_return_pct" not in changed:  # blank keeps the default for the (maybe new) horizon
            v.pop("expected_return_pct")
        body = GoalUpdate.model_validate(v)
        assert body.target_date and body.target_amount  # always present here
        if body.target_date <= today():
            raise AppError("The target date has to be in the future")
        p = progress(
            body.target_amount,
            body.current_amount or Decimal(0),
            body.monthly_contribution or Decimal(0),
            body.target_date,
            today(),
            body.expected_return_pct if "expected_return_pct" in changed else g.expected_return_pct,
        )
        return [
            Driver("Shortfall", p.shortfall),
            Driver("Projected value", p.projected_value),
            Driver("Monthly amount needed", p.required_monthly),
            Driver("Target", body.target_amount),
            Driver("Target date", body.target_date.isoformat(), "date"),
            Driver("Months left", Decimal(p.months_left), "months"),
            Driver("Assumed yearly return", p.assumed_return_pct, "pct"),
            Driver("Status", p.status.replace("_", " "), "text"),
        ]

    async def propose(changed: dict[str, Any], label: str) -> Draft:
        keys = {"target_date" if k == "target_age" else k for k in changed}
        if keys - GOAL_SAVES:
            raise AppError("Only the target, date and monthly contribution can be suggested as a change")
        v = values(changed)
        return await proposals.draft_update(
            session, user, "goal.update", g.id, _jsonable({k: v[k] for k in keys})
        )

    return Scenario(scrub(g.name), GOAL_FIELDS, base, run, propose, {})


# ---- Tax --------------------------------------------------------------------------------------


def _tax_fields() -> tuple[dict[str, Field], dict[str, str]]:
    fields, help_ = [], {}
    for name, f in TaxInputs.model_fields.items():
        if name == "age_group":
            continue
        kind: FieldKind = "bool" if f.annotation is bool else "inr"
        fields.append(Field(name, name.replace("_", " ").capitalize(), kind))
        if f.description:
            help_[name] = f.description
    return _fields(*fields), help_


TAX_FIELDS, TAX_HELP = _tax_fields()


async def _tax(session: AsyncSession, user: CurrentUser, code: str | None) -> Scenario:
    code = code or current_year(tax.today()).code
    plan = await tax.get_plan(session, user, code)
    year = tax.tax_year(code)
    base = plan.inputs.model_dump()
    mine = plan.regime.value

    def run(changed: dict[str, Any]) -> list[Driver]:
        r = tax.report(TaxInputs.model_validate({**base, **changed}), year, plan.regime)
        regimes = sorted([("new", r.new), ("old", r.old)], key=lambda x: x[0] != mine)
        return [
            *(
                Driver(f"Tax under the {k} regime{' (yours)' if k == mine else ''}", v.total_tax)
                for k, v in regimes
            ),
            Driver("Lower regime", r.better.value if r.better else "Same either way", "text"),
            Driver("Deductions counted (old regime)", r.old.total_deductions),
        ]

    async def propose(changed: dict[str, Any], label: str) -> Draft:
        return await proposals.draft_tax(session, user, code, None, _jsonable(changed))

    return Scenario(f"Your tax for {code}", TAX_FIELDS, base, run, propose, TAX_HELP)


# ---- Calculators ------------------------------------------------------------------------------

UNIT_KINDS: dict[str | None, FieldKind] = {
    "inr": "inr",
    "pct": "pct",
    "years": "years",
    "months": "months",
    "age": "years",
}


def _calculator(session: AsyncSession, user: CurrentUser, key: str, raw: dict[str, Any]) -> Scenario:
    c = calculator(key)
    inputs, _ = run_raw(c, raw)  # bad inputs are the same 422 the calculator's endpoint gives
    base = inputs.model_dump(mode="json")
    fields, help_ = [], {}
    for f in field_specs(c.inputs):
        if f.type not in PREFILL:
            continue
        kind: FieldKind = (
            "bool"
            if f.type == "boolean"
            else "choice"
            if f.type == "enum"
            else UNIT_KINDS.get(f.unit, "number")
        )
        fields.append(Field(f.name, f.label, kind, tuple(o.value for o in f.options or ())))
        if f.help:
            help_[f.name] = f.help

    def run(changed: dict[str, Any]) -> list[Driver]:
        _, result = run_raw(c, {**base, **_jsonable(changed)})
        ranked = sorted(result.metrics, key=lambda m: not m.emphasis)  # the headline figures first
        return [Driver(m.label, m.value, m.kind) for m in ranked]

    async def propose(changed: dict[str, Any], label: str) -> Draft:
        values = {"calculator": c.key, "name": f"What if: {label}", "inputs": {**base, **_jsonable(changed)}}
        return proposals.draft_create("plan.create", values)

    return Scenario(f"{c.name} calculator", _fields(*fields), base, run, propose, help_)


async def load(session: AsyncSession, user: CurrentUser, s: SubjectIn) -> Scenario:
    match s.kind:
        case "goal":
            try:
                goal_id = uuid.UUID(s.id or "")
            except ValueError:
                raise NotFound("Goal not found") from None
            return await _goal(session, user, goal_id)
        case "tax":
            return await _tax(session, user, s.id)
        case "calculator":
            return _calculator(session, user, s.id or "", s.inputs or {})
    raise AppError(f"What-if doesn't work for a {s.kind}.")


# ---- Comparing --------------------------------------------------------------------------------


def _problem(e: Exception) -> str:
    if isinstance(e, ValidationError | RequestValidationError):
        err = e.errors()[0]
        where = [str(x) for x in err["loc"] if x not in ("body", "inputs")]
        return f"{'.'.join(where)}: {err['msg']}" if where else str(err["msg"])
    return e.message if isinstance(e, AppError) else str(e)


@dataclass
class Tried:
    label: str
    changed: dict[str, Any]
    figures: list[Compared]


def tried(
    sc: Scenario, baseline: list[Driver], label: str, changes: list[Change], stated: set[Decimal]
) -> tuple[Tried | None, list[str]]:
    """One scenario: its changes applied, checked and run, or the notes on why it couldn't be."""
    changed, dropped = apply(sc.base, changes, sc.fields, stated)
    if not changed:
        return None, dropped or [f"{label}: that's how things are now"]
    try:
        figures = sc.run(changed)
    except (ValidationError, RequestValidationError, AppError) as e:
        return None, [*dropped, f"{label}: {_problem(e)}"]
    return Tried(label, changed, compare(baseline, figures)), dropped


def _label(raw: str, i: int, allowed: set[Decimal]) -> str:
    label = scrub(raw).strip()
    return label if label and not ungrounded(label, allowed) else f"Option {i}"


def _menu(sc: Scenario) -> list[dict[str, Any]]:
    return [
        {
            "name": f.name,
            "label": f.label,
            "now": sc.base.get(f.name),
            **({"means": sc.help[f.name]} if f.name in sc.help else {}),
            **({"options": list(f.options)} if f.options else {}),
        }
        for f in sc.fields.values()
    ]


def _figure(c: Compared | Driver) -> FigureOut:
    return FigureOut(label=c.label, value=c.value, kind=c.kind, change=getattr(c, "change", None))


async def what_if(session: AsyncSession, user: CurrentUser, body: WhatIfIn) -> WhatIfOut:
    feature = FEATURES[f"whatif.{body.subject.kind}"]
    access = await metering.check(session, user, feature.key)
    sc = await load(session, user, body.subject)  # 404 for someone else's goal, 422 for bad inputs
    await hit(f"ai:whatif:{user.id}", limit=30, window_seconds=3600)
    baseline = sc.run({})

    question = scrub(body.question)
    a = gateway.agent(feature, instructions=INSTRUCTIONS, output_schema=ScenarioDraft)
    message = (
        f"<subject>{sc.title}</subject>\n"
        f"<fields>{json.dumps(_menu(sc), default=str, separators=(',', ':'))}</fields>\n"
        f"<question>{question}</question>"
    )
    out, usage = await gateway.run(session, user, feature, a, message)
    draft = (
        out.content
        if isinstance(out.content, ScenarioDraft)
        else ScenarioDraft.model_validate_json(str(out.content))
    )

    stated = stated_numbers(question, {})
    results: list[Tried] = []
    dropped: list[str] = []
    for i, v in enumerate(draft.variants, 1):
        label = _label(v.label, i, grounded_set([question]))
        changes = [Change(c.field, c.value, c.mode) for c in v.changes]
        t, notes = tried(sc, baseline, label, changes, stated)
        dropped += notes
        if t is not None and all(t.changed != r.changed for r in results):
            results.append(t)

    drafts: list[Draft | None] = []
    for t in results:
        try:
            drafts.append(await sc.propose(t.changed, t.label))
        except (ValidationError, RequestValidationError, AppError):
            drafts.append(None)  # compared, but not something that can be saved as it stands
    rows = iter(await proposals.save(session, user, [d for d in drafts if d], None, usage.id))
    saved = [proposals.out(next(rows)) if d else None for d in drafts]

    clarify = None
    if not results:
        clarify = draft.clarify or "Which figure would you like to change, and to what?"
    record(
        session,
        "ai.whatif.compared",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_usage",
        entity_id=usage.id,
        data={"feature": feature.key, "variants": len(results), "dropped": len(dropped)},
    )
    await metering.charge(session, user, usage, access.price)
    await session.commit()
    return WhatIfOut(
        feature=feature.key,
        title=sc.title,
        baseline=[_figure(d) for d in baseline],
        variants=[
            ScenarioOut(
                label=t.label,
                changes=[
                    FieldChangeOut(
                        field=k,
                        label=sc.fields[k].label,
                        before=sc.base.get(k),
                        after=v,
                        kind=sc.fields[k].kind,
                    )
                    for k, v in t.changed.items()
                ],
                figures=[_figure(c) for c in t.figures],
                proposal=p,
            )
            for t, p in zip(results, saved, strict=True)
        ],
        dropped=dropped,
        clarify=clarify,
        usage_id=usage.id,
        charged_inr=usage.charge_inr,
    )
