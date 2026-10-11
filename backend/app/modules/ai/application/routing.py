"""Calculator routing (capability C2): "What can I work out?" A question picks one of the calculators, with
the values it states filled in. The model only chooses; the server keeps a value only if the question or the
person's profile states it (so the model can't invent or work out a figure) and the calculator accepts it.
Nothing runs or is saved: the calculator opens and the person runs it."""

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, numbers_in, scrub
from app.modules.ai.infrastructure import gateway
from app.modules.ai.schemas.help import CalculatorRef, QuestionIn, RouteDraft, RouteOut
from app.modules.calculators.application.registry import CATALOGUE, REGISTRY
from app.modules.calculators.schemas.catalogue import CalculatorInfo, FieldSpec
from app.modules.profile.application.service import get_profile
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rate_limit import hit

FEATURE = FEATURES["calculators.route"]
PREFILL = ("number", "integer", "boolean", "enum")
"""Field types that can be filled in; lists and free text are left to the person."""
UNITS = (Decimal(1), Decimal(1000), Decimal(100_000), Decimal(10_000_000))
"""How people write amounts: as is, in thousands (50k), lakh (80L) or crore."""

INSTRUCTIONS = [
    *RULES,
    "Pick the one calculator from the list that best answers the person's question. key: its key. "
    "reason: one sentence on why it answers the question. alternatives: up to two other keys worth trying.",
    "If the question is too vague to choose, or no calculator fits, leave key empty and put one short "
    "question back in clarify.",
    "inputs: values for the chosen calculator's fields, by field name, only where the question or the "
    "person's profile states them. Write amounts in rupees as plain numbers (80 lakh is 8000000, 50k is "
    "50000) and percentages as numbers (9% is 9). Leave out anything not stated; the calculator's defaults "
    "cover it. Never work a value out from others.",
]


def _menu() -> list[dict[str, Any]]:
    return [
        {
            "key": c.key,
            "name": c.name,
            "what_it_does": c.summary,
            "fields": [
                {
                    "name": f.name,
                    "label": f.label,
                    "unit": f.unit,
                    **({"options": [o.value for o in f.options]} if f.options else {}),
                }
                for f in c.fields
                if f.type in PREFILL
            ],
        }
        for c in CATALOGUE
    ]


WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
"""Small counts are often written out: "two years later"."""


def stated_numbers(question: str, profile: dict[str, Any]) -> set[Decimal]:
    """Every figure the person gave: in the question (in any of the ways amounts are written) or profile."""
    out = {n * u for n in numbers_in(question) for u in UNITS}
    words = set(re.findall(r"[a-z]+", question.lower()))
    out |= {Decimal(i) for i, w in enumerate(WORDS, 1) if w in words}
    return {v.normalize() for v in out | numbers_in(profile)}


def _number(v: Any) -> Decimal | None:
    if isinstance(v, bool):
        return None
    try:
        return Decimal(str(v)).normalize()
    except InvalidOperation:
        return None


def prefill(
    calc: CalculatorInfo, raw: dict[str, Any], stated: set[Decimal]
) -> tuple[dict[str, Any], list[str]]:
    """The values worth keeping, and a note for each one left out. Pure, so each rule is tested."""
    fields: dict[str, FieldSpec] = {f.name: f for f in calc.fields if f.type in PREFILL}
    kept: dict[str, Any] = {}
    dropped: list[str] = []
    for name, value in raw.items():
        f = fields.get(name)
        if f is None:
            dropped.append(f"“{name}” isn't one of this calculator's inputs")
        elif f.type in ("number", "integer") and _number(value) not in stated:
            dropped.append(f"{f.label}: {value} isn't in your question or profile")
        else:
            kept[name] = value

    # Then the calculator's own checks: drop what it rejects, one field at a time.
    model = REGISTRY[calc.key].inputs
    for _ in range(len(kept) + 1):
        try:
            valid = model.model_validate({**calc.defaults, **kept}).model_dump(mode="json")
            return {k: valid[k] for k in kept}, dropped
        except ValidationError as e:
            bad = {str(err["loc"][0]) for err in e.errors() if err["loc"] and err["loc"][0] in kept}
            if not bad:  # a rule across fields: keep none rather than guess which
                bad = set(kept)
            for name in bad:
                dropped.append(f"{fields[name].label}: {kept.pop(name)} isn't valid here")
    return {}, dropped


def _ref(key: str) -> CalculatorRef | None:
    c = REGISTRY.get(key)
    return CalculatorRef(key=c.key, name=c.name) if c else None


async def route(session: AsyncSession, user: CurrentUser, body: QuestionIn) -> RouteOut:
    access = await metering.check(session, user, FEATURE.key)
    await hit(f"ai:route:{user.id}", limit=30, window_seconds=3600)
    p = await get_profile(session, user.id)
    profile = {
        k: v
        for k, v in {
            "age": p.age,
            "monthly_income": p.monthly_income,
            "monthly_expenses": p.monthly_expenses,
            "dependents": p.dependents,
            "employment_type": p.employment_type,
            "risk_appetite": p.risk_appetite,
        }.items()
        if v is not None
    }
    question = scrub(body.question)
    a = gateway.agent(FEATURE, instructions=INSTRUCTIONS, output_schema=RouteDraft)
    message = (
        f"<calculators>\n{json.dumps(_menu(), separators=(',', ':'))}\n</calculators>\n"
        f"<profile>{json.dumps(profile, default=str)}</profile>\n<question>{question}</question>"
    )
    out, usage = await gateway.run(session, user, FEATURE, a, message)
    draft = (
        out.content
        if isinstance(out.content, RouteDraft)
        else RouteDraft.model_validate_json(str(out.content))
    )

    chosen = _ref(draft.key or "")
    inputs: dict[str, Any] = {}
    dropped: list[str] = []
    if chosen:
        calc = next(c for c in CATALOGUE if c.key == chosen.key)
        inputs, dropped = prefill(calc, draft.inputs, stated_numbers(question, profile))
    alternatives = [r for k in dict.fromkeys(draft.alternatives) if k != draft.key and (r := _ref(k))]
    clarify = draft.clarify if not chosen else None
    if not chosen and not clarify:
        clarify = "Which calculation do you have in mind? Say what you'd like to work out."
    record(
        session,
        "ai.calculators.routed",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_usage",
        entity_id=usage.id,
        data={"key": chosen.key if chosen else None, "filled": len(inputs), "dropped": len(dropped)},
    )
    await metering.charge(session, user, usage, access.price)
    await session.commit()
    return RouteOut(
        calculator=chosen,
        reason=draft.reason if chosen else "",
        inputs=inputs,
        dropped=dropped,
        alternatives=alternatives,
        clarify=clarify,
        usage_id=usage.id,
        charged_inr=usage.charge_inr,
    )
