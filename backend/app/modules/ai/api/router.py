import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select

from app.core.db import DbSession
from app.modules.ai.application import (
    assist,
    copilot,
    explain,
    insights,
    metering,
    operations,
    proposals,
    routing,
    whatif,
)
from app.modules.ai.application import help as help_bot
from app.modules.ai.domain.access import MESSAGES
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.infrastructure import gateway
from app.modules.ai.schemas.admin import (
    AdminQuestionIn,
    AuditSearchOut,
    FaqSuggestionsOut,
    PickDraftIn,
    PickDraftOut,
    PostDraftIn,
    PostDraftOut,
    SalesAnswerOut,
)
from app.modules.ai.schemas.ai import (
    AccessOut,
    AISettingsIn,
    AISettingsOut,
    AIStatusOut,
    AskIn,
    AskOut,
    ConversationDetail,
    ConversationOut,
    EventIn,
    FeatureAccessOut,
    FeatureOperations,
    FeatureSettingIn,
    InsightsOut,
    OperationsOut,
)
from app.modules.ai.schemas.explain import ExplainOut, SubjectIn
from app.modules.ai.schemas.help import HelpAnswerOut, QuestionIn, RouteOut
from app.modules.ai.schemas.proposals import ProposalOut
from app.modules.ai.schemas.whatif import WhatIfIn, WhatIfOut
from app.modules.wallet.infrastructure.models import Wallet
from app.platform.deps import Authenticated, CurrentUser, client_ip, require
from app.platform.rbac import Permission

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AIStatusOut)
async def status(_: Authenticated) -> AIStatusOut:
    return AIStatusOut(enabled=gateway.enabled())


@router.get("/access", response_model=AccessOut)
async def access(user: Authenticated, session: DbSession) -> AccessOut:
    """Every AI feature with whether this person can use it now, why not, and its price for them. Locked
    features are shown, not hidden, so the app can say how to unlock them."""
    decisions = await metering.access_all(session, user)
    balance = await session.scalar(select(Wallet.balance).where(Wallet.user_id == user.id))
    return AccessOut(
        balance_inr=balance or Decimal(0),
        features=[
            FeatureAccessOut(
                key=key,
                label=f.label,
                audience=f.audience,
                allowed=d.allowed,
                reason=d.reason,
                message=MESSAGES[d.reason] if d.reason else None,
                price_inr=d.price,
            )
            for key, f in FEATURES.items()
            if (d := decisions[key]) and (f.audience == "user" or f.permission in user.permissions)
        ],
    )


@router.post("/events", status_code=204)
async def post_event(body: EventIn, user: Authenticated, session: DbSession) -> Response:
    """Records that a feature was seen, or what happened to one of the person's AI results."""
    await metering.outcome(session, user, body.feature, body.event, body.ref_id)
    return Response(status_code=204)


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


@router.post("/explain", response_model=ExplainOut)
async def explain_subject(body: SubjectIn, user: Authenticated, session: DbSession) -> ExplainOut:
    """Explains a result the page shows. The server loads or recomputes the figures; the same explanation
    is returned free until they change."""
    return await explain.explain(session, user, body)


@router.post("/help", response_model=HelpAnswerOut)
async def help_answer(body: QuestionIn, user: Authenticated, session: DbSession) -> HelpAnswerOut:
    """Answers a question about using the app from the tenant's help pages, citing them. Free."""
    return await help_bot.answer(session, user, body)


@router.post("/calculators/route", response_model=RouteOut)
async def route_calculator(body: QuestionIn, user: Authenticated, session: DbSession) -> RouteOut:
    """Picks the calculator for a question, with the values it states. Nothing is run or saved."""
    return await routing.route(session, user, body)


@router.post("/what-if", response_model=WhatIfOut)
async def what_if(body: WhatIfIn, user: Authenticated, session: DbSession) -> WhatIfOut:
    """Compares a goal, tax year or calculator result with the changes a question asks about. Nothing is
    saved: each scenario comes with a suggestion to confirm."""
    return await whatif.what_if(session, user, body)


@router.post("/proposals/{proposal_id}/confirm", response_model=ProposalOut)
async def confirm_proposal(proposal_id: uuid.UUID, user: Authenticated, session: DbSession) -> ProposalOut:
    """Applies a change the copilot suggested, through the module's own checks. 409 if it was already
    decided, has expired, or the record changed since it was suggested."""
    return await proposals.confirm(session, user, proposal_id)


@router.post("/proposals/{proposal_id}/reject", response_model=ProposalOut)
async def reject_proposal(proposal_id: uuid.UUID, user: Authenticated, session: DbSession) -> ProposalOut:
    return await proposals.reject(session, user, proposal_id)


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


# ---- Admin: AI operations -------------------------------------------------------------------

admin_router = APIRouter(prefix="/admin/ai", tags=["admin"])

AIReader = Annotated[CurrentUser, Depends(require(Permission.AI_USAGE_READ))]
AIManager = Annotated[CurrentUser, Depends(require(Permission.AI_MANAGE))]


@admin_router.get("/operations", response_model=OperationsOut)
async def get_operations(
    session: DbSession,
    admin: AIReader,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
    tenant_id: uuid.UUID | None = None,
) -> OperationsOut:
    """Per feature: adoption, outcomes, ratings, cost, revenue and latency, plus the platform settings."""
    return await operations.operations(session, admin, days, tenant_id)


@admin_router.get("/settings", response_model=AISettingsOut)
async def get_settings(session: DbSession, _: AIReader) -> AISettingsOut:
    return await operations.settings_out(session)


@admin_router.put("/settings", response_model=AISettingsOut)
async def put_settings(
    body: AISettingsIn, request: Request, session: DbSession, admin: AIManager
) -> AISettingsOut:
    """The kill switch, the monthly budget and the per-person daily limit. These apply to everyone."""
    return await operations.update_settings(session, admin, body, client_ip(request))


@admin_router.put("/features/{key}", response_model=FeatureOperations)
async def put_feature(
    key: str, body: FeatureSettingIn, request: Request, session: DbSession, admin: AIManager
) -> FeatureOperations:
    return await operations.update_feature(session, admin, key, body, client_ip(request))


# ---- Admin: AI assistants -------------------------------------------------------------------
# Each needs the permission for the screen it helps with (checked here) and the AI permission for the
# feature (checked by metering, so a refusal is recorded). Nothing is saved or changed: the result goes
# back to the screen for a person to review.

Editor = Annotated[CurrentUser, Depends(require(Permission.CONTENT_MANAGE))]
Cataloguer = Annotated[CurrentUser, Depends(require(Permission.CATALOG_MANAGE))]
Auditor = Annotated[CurrentUser, Depends(require(Permission.AUDIT_READ))]
SalesReader = Annotated[CurrentUser, Depends(require(Permission.SALES_READ))]


@admin_router.post("/blog-draft", response_model=PostDraftOut)
async def blog_draft(body: PostDraftIn, session: DbSession, admin: Editor) -> PostDraftOut:
    """A blog post draft with compliance findings to fix before publishing."""
    return await assist.draft_post(session, admin, body)


@admin_router.post("/pick-draft", response_model=PickDraftOut)
async def pick_draft(body: PickDraftIn, session: DbSession, admin: Cataloguer) -> PickDraftOut:
    """A Smart Pick write-up from research notes, with compliance findings and figures not in the notes."""
    return await assist.draft_pick(session, admin, body)


@admin_router.post("/faq-suggestions", response_model=FaqSuggestionsOut)
async def faq_suggestions(
    session: DbSession, admin: Editor, tenant_id: uuid.UUID | None = None
) -> FaqSuggestionsOut:
    """FAQ drafts from the questions the help bot couldn't answer. Nothing is saved; 409 if there are none."""
    return await assist.suggest_faqs(session, admin, tenant_id)


@admin_router.post("/audit-search", response_model=AuditSearchOut)
async def audit_search(body: AdminQuestionIn, session: DbSession, admin: Auditor) -> AuditSearchOut:
    """Turns a question into filters for GET /admin/audit. The model never sees log entries."""
    return await assist.search_audit(session, admin, body)


@admin_router.post("/sales-ask", response_model=SalesAnswerOut)
async def sales_ask(body: AdminQuestionIn, session: DbSession, admin: SalesReader) -> SalesAnswerOut:
    """Answers a question about sales from the sales report, in your scope. No customer details."""
    return await assist.ask_sales(session, admin, body)
