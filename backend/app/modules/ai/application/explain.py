"""Explain this (capability C1): a plain-words narration of a result the page already shows. Python loads or
recomputes the result and works out its drivers; the model only narrates them, and any figure it writes
that isn't among them is flagged. An explanation is reused, free, until the subject's figures change."""

import hashlib
import json
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering, subjects
from app.modules.ai.domain.features import EXPLAIN, FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, ungrounded
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIExplanation
from app.modules.ai.schemas.explain import DriverOut, ExplainOut, ExplanationDraft, SubjectIn
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rate_limit import hit
from app.shared.errors import AppError

INSTRUCTIONS = [
    *RULES,
    "Explain the result described in the data to the person it belongs to, in plain words. The drivers "
    "are the figures it rests on, already worked out: walk through how they lead to the result.",
    "Quote figures exactly as given; never add, subtract or estimate. If something can't be explained "
    "from the data, say so instead of guessing.",
    "Say what the result means for them, not what to buy. Mention an assumption only if it matters.",
]


def _hash(facts: subjects.Facts, prompt_version: str) -> str:
    """Changes when the figures or the prompt do, either of which makes a kept explanation out of date."""
    raw = json.dumps([prompt_version, facts.for_model()], sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def _out(
    feature: str, facts: subjects.Facts, payload: dict[str, Any], cached: bool, charged: Decimal = Decimal(0)
) -> ExplainOut:
    return ExplainOut(
        feature=feature,
        title=facts.title,
        summary=payload["summary"],
        steps=payload["steps"],
        caveats=payload["caveats"],
        drivers=[DriverOut(label=d.label, value=d.value, kind=d.kind) for d in facts.drivers],
        unverified=payload["unverified"],
        usage_id=payload.get("usage_id"),
        cached=cached,
        charged_inr=charged,
    )


async def explain(session: AsyncSession, user: CurrentUser, subject: SubjectIn) -> ExplainOut:
    if subject.kind not in EXPLAIN:
        raise AppError(f"There is nothing to explain for a {subject.kind}.")
    feature = FEATURES[f"explain.{subject.kind}"]
    access = await metering.check(session, user, feature.key)
    facts = await subjects.load(session, user, subject)  # 404 for someone else's goal, 422 for bad inputs
    digest = _hash(facts, feature.prompt_version)

    kept = await session.scalar(
        select(AIExplanation).where(AIExplanation.user_id == user.id, AIExplanation.subject == facts.ref)
    )
    if kept is not None and kept.facts_hash == digest:
        return _out(feature.key, facts, kept.payload, cached=True)

    await hit(f"ai:explain:{user.id}", limit=60, window_seconds=3600)
    a = gateway.agent(feature, instructions=INSTRUCTIONS, output_schema=ExplanationDraft)
    out, usage = await gateway.run(session, user, feature, a, json.dumps(facts.for_model(), default=str))
    draft = (
        out.content
        if isinstance(out.content, ExplanationDraft)
        else ExplanationDraft.model_validate_json(str(out.content))
    )
    text = " ".join([draft.summary, *draft.steps, *draft.caveats])
    unverified = ungrounded(text, grounded_set([facts.for_model()]))
    payload = {**draft.model_dump(), "unverified": unverified, "usage_id": str(usage.id)}

    values = {"facts_hash": digest, "payload": payload, "usage_id": usage.id, "feature": feature.key}
    await session.execute(
        insert(AIExplanation)
        .values(user_id=user.id, tenant_id=user.tenant_id, subject=facts.ref, **values)
        .on_conflict_do_update(index_elements=["user_id", "subject"], set_=values)
    )
    record(
        session,
        "ai.explained",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type=subject.kind,
        data={"feature": feature.key, "unverified": len(unverified)},
    )
    await metering.charge(session, user, usage, access.price)
    await session.commit()
    return _out(feature.key, facts, payload, cached=False, charged=usage.charge_inr)
