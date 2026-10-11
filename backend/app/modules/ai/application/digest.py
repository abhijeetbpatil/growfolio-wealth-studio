"""The weekly digest (capability C5), for people who opt in. It's written only from the nudges the triggers
already found: the model turns them into a short read, and any figure it writes that isn't in them sends the
digest back to the rule text. With AI off, or out of budget, the rule text goes out instead.

Free to the person, but it still counts towards their daily limit and the platform budget."""

import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, scrub, ungrounded
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIUsage
from app.modules.ai.schemas.ai import DigestDraft
from app.modules.inbox.application import service as inbox
from app.modules.inbox.infrastructure.models import Notification
from app.platform.audit.service import record
from app.platform.deps import CurrentUser

FEATURE = FEATURES["digest.weekly"]
TITLE = "Your week"

INSTRUCTIONS = [
    *RULES,
    "Write this person's weekly money summary from the nudges given, which are everything that needs "
    "their attention this week.",
    "headline: one short sentence. summary: two to four sentences, most urgent first. Say what each "
    "matters for and where in the app to act; merge nudges about the same thing.",
    "Use only the figures in the nudges. Address the reader as 'you'. No greetings, no markdown, no emoji.",
]


def week_key(now: datetime) -> str:
    y, w, _ = now.isocalendar()
    return f"digest:{y}-W{w:02d}"


def rules_text(nudges: list[Notification]) -> str:
    act = [n.title for n in nudges if n.tone == "act"]
    watch = [n.title for n in nudges if n.tone != "act"]
    parts = []
    if act:
        parts.append(f"Needs action: {'; '.join(act)}.")
    if watch:
        parts.append(f"Worth a look: {'; '.join(watch)}.")
    return " ".join(parts)


async def _ai(
    session: AsyncSession, user: CurrentUser, nudges: list[Notification]
) -> tuple[DigestDraft | None, AIUsage | None]:
    """The model's draft if it can be kept, and the usage row if the model ran. Never raises for AI."""
    try:
        access = await metering.check(session, user, FEATURE.key)
        facts = [
            {"area": n.area, "urgent": n.tone == "act", "title": scrub(n.title), "detail": scrub(n.body)}
            for n in nudges
        ]
        a = gateway.agent(FEATURE, instructions=INSTRUCTIONS, output_schema=DigestDraft)
        message = f"<nudges>\n{json.dumps(facts, indent=1)}\n</nudges>\nWrite the weekly summary."
        out, usage = await gateway.run(session, user, FEATURE, a, message)
    except (gateway.AIUnavailable, metering.AIBlocked):
        return None, None
    draft = out.content
    if not isinstance(draft, DigestDraft):  # Agno hands back text when the schema didn't parse
        draft = DigestDraft.model_validate_json(str(draft))
    allowed = grounded_set([facts])
    if ungrounded(draft.headline, allowed) or ungrounded(draft.summary, allowed):
        return None, usage
    await metering.charge(session, user, usage, access.price)
    return draft, usage


async def write(session: AsyncSession, user: CurrentUser) -> Notification | None:
    """This week's digest, into the inbox. Once a week at most, and only when something needs attention."""
    key = week_key(datetime.now(UTC))
    existing = await session.scalar(
        select(Notification).where(Notification.user_id == user.id, Notification.key == key)
    )
    if existing is not None:
        return existing
    await inbox.sync(session, user)
    nudges = await inbox.active(session, user, digest=False)
    if not nudges:
        await session.commit()
        return None

    draft, usage = await _ai(session, user, nudges)
    row = Notification(
        user_id=user.id,
        tenant_id=user.tenant_id,
        key=key,
        area=inbox.DIGEST,
        tone="act" if any(n.tone == "act" for n in nudges) else "watch",
        title=draft.headline if draft else TITLE,
        body=draft.summary if draft else rules_text(nudges),
        source="ai" if draft else "rules",
        usage_id=usage.id if draft and usage else None,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    await session.flush()
    record(
        session,
        "ai.digest.generated",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="notification",
        entity_id=row.id,
        # dropped: the model wrote a figure that isn't in the nudges, so the rule text went out instead.
        data={"source": row.source, "nudges": len(nudges), "dropped": usage is not None and draft is None},
    )
    await session.commit()
    return row
