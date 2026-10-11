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
