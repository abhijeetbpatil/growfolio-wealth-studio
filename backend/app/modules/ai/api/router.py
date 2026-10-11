import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import Integer, cast, func, select

from app.core.db import DbSession
from app.modules.ai.application import copilot, insights
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIUsage
from app.modules.ai.schemas.ai import (
    AIStatusOut,
    AskIn,
    AskOut,
    ConversationDetail,
    ConversationOut,
    InsightsOut,
    UsageDay,
    UsageLine,
    UsageOut,
)
from app.platform.deps import Authenticated, CurrentUser, require
from app.platform.rbac import Permission, scoped_tenant

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AIStatusOut)
async def status(_: Authenticated) -> AIStatusOut:
    return AIStatusOut(enabled=gateway.enabled())


@router.get("/insights", response_model=InsightsOut)
async def get_insights(user: Authenticated, session: DbSession) -> InsightsOut:
    return await insights.get_insights(session, user)


@router.post("/insights/refresh", response_model=InsightsOut, status_code=202)
async def refresh_insights(user: Authenticated, session: DbSession) -> InsightsOut:
    """Queues a fresh AI write-up; poll GET /ai/insights until `refreshing` is false."""
    return await insights.request_refresh(session, user)


@router.post("/copilot", response_model=AskOut)
async def ask(body: AskIn, user: Authenticated, session: DbSession) -> AskOut:
    return await copilot.ask(session, user, body)


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(user: Authenticated, session: DbSession) -> list[ConversationOut]:
    return await copilot.list_conversations(session, user)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID, user: Authenticated, session: DbSession
) -> ConversationDetail:
    return await copilot.get_conversation(session, user, conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID, user: Authenticated, session: DbSession
) -> Response:
    await copilot.delete_conversation(session, user, conversation_id)
    return Response(status_code=204)


# ---- Admin: usage and cost ------------------------------------------------------------------

admin_router = APIRouter(prefix="/admin/ai", tags=["admin"])


def _line(key: str, row: Any) -> UsageLine:
    return UsageLine(
        key=key,
        calls=row.calls,
        failed=row.failed or 0,
        input_tokens=row.input_tokens or 0,
        output_tokens=row.output_tokens or 0,
        cost_usd=row.cost_usd or Decimal(0),
    )


@admin_router.get("/usage", response_model=UsageOut)
async def usage(
    session: DbSession,
    admin: Annotated[CurrentUser, Depends(require(Permission.AI_USAGE_READ))],
    days: Annotated[int, Query(ge=1, le=366)] = 30,
    tenant_id: uuid.UUID | None = None,
) -> UsageOut:
    """Calls, tokens and cost for the admin's tenant (super admins: any tenant, or all when omitted)."""
    tenant = scoped_tenant(admin.role, admin.tenant_id, tenant_id)
    since = datetime.now(UTC) - timedelta(days=days)
    where = [AIUsage.created_at >= since, *([AIUsage.tenant_id == tenant] if tenant else [])]
    totals = (
        func.count().label("calls"),
        func.sum(cast(~AIUsage.ok, Integer)).label("failed"),
        func.sum(AIUsage.input_tokens).label("input_tokens"),
        func.sum(AIUsage.output_tokens).label("output_tokens"),
        func.sum(AIUsage.cost_usd).label("cost_usd"),
    )
    total = (await session.execute(select(*totals).where(*where))).one()
    purposes = await session.execute(
        select(AIUsage.purpose, *totals).where(*where).group_by(AIUsage.purpose).order_by(AIUsage.purpose)
    )
    models = await session.execute(
        select(AIUsage.model, *totals).where(*where).group_by(AIUsage.model).order_by(AIUsage.model)
    )
    day = func.date(AIUsage.created_at)
    by_day = await session.execute(
        select(day.label("day"), func.count().label("calls"), func.sum(AIUsage.cost_usd).label("cost"))
        .where(*where)
        .group_by(day)
        .order_by(day)
    )
    return UsageOut(
        days=days,
        total=_line("all", total),
        by_purpose=[_line(r.purpose, r) for r in purposes],
        by_model=[_line(r.model, r) for r in models],
        by_day=[UsageDay(day=r.day, calls=r.calls, cost_usd=r.cost or Decimal(0)) for r in by_day],
    )
