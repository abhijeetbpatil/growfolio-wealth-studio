import asyncio
import smtplib
import uuid
from datetime import UTC, datetime
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.worker.celery_app import celery_app

REFRESH_BATCH = 1000


@celery_app.task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5)  # type: ignore[untyped-decorator]
def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
        smtp.send_message(msg)


def _session() -> tuple[AsyncSession, AsyncEngine]:
    # Each task runs its own event loop, so it can't share the API's pooled engine.
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    return AsyncSession(engine, expire_on_commit=False), engine


async def _refresh_insights(user_id: uuid.UUID) -> None:
    from app.modules.ai.application import insights
    from app.platform.deps import as_current
    from app.platform.identity.models import User

    session, engine = _session()
    try:
        user = await session.get(User, user_id)
        if user is None or not user.is_active:
            return
        await insights.refresh(session, await as_current(session, user))
    finally:
        await session.close()
        await engine.dispose()


@celery_app.task(acks_late=True, max_retries=0)  # type: ignore[untyped-decorator]
def refresh_insights(user_id: str) -> None:
    """Writes one user's dashboard insights. Falls back to rule-based ones itself if the model fails."""
    asyncio.run(_refresh_insights(uuid.UUID(user_id)))


async def _due_for_refresh() -> list[uuid.UUID]:
    from app.modules.ai.application.insights import STALE_AFTER
    from app.modules.ai.infrastructure.models import AIInsight
    from app.platform.identity.models import RolePermission, User
    from app.platform.rbac import Permission, Role

    unmetered = select(RolePermission.role_key).where(RolePermission.permission == Permission.AI_UNMETERED)
    session, engine = _session()
    try:
        rows = await session.scalars(
            select(AIInsight.user_id)
            .join(User, User.id == AIInsight.user_id)
            .where(
                AIInsight.generated_at < datetime.now(UTC) - STALE_AFTER,
                User.is_active,
                # Paid users refresh (and pay) when they choose; only unmetered roles get the weekly run.
                (User.role == Role.SUPER_ADMIN) | User.role.in_(unmetered),
            )
            .order_by(AIInsight.generated_at)
            .limit(REFRESH_BATCH)
        )
        return list(rows)
    finally:
        await session.close()
        await engine.dispose()


@celery_app.task  # type: ignore[untyped-decorator]
def refresh_stale_insights() -> int:
    """Weekly: re-queue insights older than a week, oldest first. Only users who've opened the dashboard
    have a row, so inactive accounts cost nothing."""
    from app.modules.ai.infrastructure import gateway

    if not gateway.enabled():
        return 0
    ids = asyncio.run(_due_for_refresh())
    for user_id in ids:
        refresh_insights.delay(str(user_id))
    return len(ids)


async def _write_digest(user_id: uuid.UUID) -> None:
    from app.modules.ai.application import digest
    from app.modules.inbox.application.service import digest_enabled
    from app.platform.deps import as_current
    from app.platform.identity.models import User

    session, engine = _session()
    try:
        user = await session.get(User, user_id)
        # Checked again here: they may have opted out since the job was queued.
        if user is None or not user.is_active or not await digest_enabled(session, user_id):
            return
        await digest.write(session, await as_current(session, user))
    finally:
        await session.close()
        await engine.dispose()


@celery_app.task(acks_late=True, max_retries=0)  # type: ignore[untyped-decorator]
def write_digest(user_id: str) -> None:
    """One person's weekly digest. Falls back to the rule text itself if the model can't be used."""
    asyncio.run(_write_digest(uuid.UUID(user_id)))


async def _opted_in() -> list[uuid.UUID]:
    from app.modules.inbox.infrastructure.models import InboxSettings
    from app.platform.identity.models import User

    session, engine = _session()
    try:
        rows = await session.scalars(
            select(InboxSettings.user_id)
            .join(User, User.id == InboxSettings.user_id)
            .where(InboxSettings.weekly_digest, User.is_active)
        )
        return list(rows)
    finally:
        await session.close()
        await engine.dispose()


@celery_app.task  # type: ignore[untyped-decorator]
def send_weekly_digests() -> int:
    """Weekly: queue a digest for everyone who asked for one. Rule text goes out when AI is off."""
    # ponytail: one task per opted-in user, all queued at once; batch by id ranges if that grows large.
    ids = asyncio.run(_opted_in())
    for user_id in ids:
        write_digest.delay(str(user_id))
    return len(ids)
