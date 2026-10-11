import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.ai.domain.access import Reason
from app.modules.ai.domain.guardrails import DISCLAIMER
from app.modules.ai.schemas.explain import SubjectIn, SubjectKind
from app.modules.ai.schemas.proposals import ProposalOut
from app.modules.dashboard.domain.signals import Area, Tone

# ---- What the models must return (validated before anything is stored or shown) -------------


class InsightDraft(BaseModel):
    area: Area
    tone: Tone
    title: str = Field(max_length=90)
    detail: str = Field(max_length=400)


class InsightsDraft(BaseModel):
    headline: str = Field(max_length=120, description="One sentence on where they stand overall.")
    summary: str = Field(max_length=700, description="Two or three sentences.")
    items: list[InsightDraft] = Field(max_length=6, description="Most urgent first.")


class DigestDraft(BaseModel):
    headline: str = Field(max_length=120, description="One short sentence on the week.")
    summary: str = Field(max_length=700, description="Two to four sentences, most urgent first.")


class CopilotDraft(BaseModel):
    answer: str = Field(max_length=4000, description="Plain text. Short paragraphs or simple lists.")
    follow_ups: list[Annotated[str, StringConstraints(max_length=120)]] = Field(
        default_factory=list, max_length=3, description="Up to three short questions they might ask next."
    )


# ---- API --------------------------------------------------------------------------------------


class InsightItemOut(InsightDraft):
    action: str
    """Where in the app to act on it: profile, net_worth, portfolio, goals, insurance or tax."""


class InsightsOut(BaseModel):
    source: Literal["ai", "rules"]
    headline: str
    summary: str
    items: list[InsightItemOut]
    generated_at: datetime
    stale: bool
    """Your figures changed after these were written."""
    refreshing: bool
    ai_enabled: bool
    disclaimer: str = DISCLAIMER


class AIStatusOut(BaseModel):
    enabled: bool
    disclaimer: str = DISCLAIMER


Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Question
    conversation_id: uuid.UUID | None = None
    """Omit to start a new conversation."""
    context: SubjectIn | None = None
    """The page the person is asking from. Its figures are loaded on the server for the copilot."""


class MessageContext(BaseModel):
    kind: SubjectKind
    title: str


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    follow_ups: list[str] = []
    tools: list[str] = []
    """What the assistant looked at, from the server's record of tool calls."""
    unverified: list[str] = []
    """Figures in the answer that don't appear in anything the assistant looked at."""
    usage_id: uuid.UUID | None = None
    """Assistant only: the AI result to rate with POST /ai/events."""
    context: MessageContext | None = None
    """User only: the page they asked from."""
    proposals: list[ProposalOut] = []
    """Assistant only: changes it suggested, each to confirm or reject."""


class ConversationOut(BaseModel):
    id: uuid.UUID
    title: str
    updated_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]
    disclaimer: str = DISCLAIMER


class AskOut(BaseModel):
    conversation: ConversationOut
    question: MessageOut
    answer: MessageOut
    charged_inr: Decimal
    """Taken from the wallet for this answer; 0 for unmetered roles."""
    disclaimer: str = DISCLAIMER


# ---- Access, metering and outcomes ----------------------------------------------------------


class FeatureAccessOut(BaseModel):
    key: str
    label: str
    audience: Literal["user", "admin"]
    allowed: bool
    reason: Reason | None
    message: str | None
    """Why it's locked, in words to show the person."""
    price_inr: Decimal
    """What one successful use costs this person; 0 for unmetered roles."""


class AccessOut(BaseModel):
    balance_inr: Decimal
    features: list[FeatureAccessOut]
    disclaimer: str = DISCLAIMER


EventName = Literal["exposed", "accepted", "edited", "rejected", "helpful", "not_helpful"]


class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: Annotated[str, StringConstraints(max_length=40)]
    event: EventName
    ref_id: uuid.UUID | None = None
    """The `usage_id` of the AI result; required for everything except `exposed`."""


# ---- Admin ----------------------------------------------------------------------------------


class AISettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    monthly_budget_usd: Annotated[Decimal, Field(ge=0, le=100000, decimal_places=2)]
    user_daily_limit: Annotated[int, Field(ge=0, le=10000)]


class AISettingsOut(AISettingsIn):
    configured: bool
    """A model key is set on the server; without one nothing runs whatever the switch says."""
    month_cost_usd: Decimal


class FeatureSettingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    price_inr: Annotated[Decimal, Field(ge=0, le=10000, decimal_places=2)]


class FeatureOperations(BaseModel):
    key: str
    label: str
    audience: Literal["user", "admin"]
    permission: str
    tier: Literal["fast", "smart"]
    enabled: bool
    price_inr: Decimal
    exposed_users: int
    """People who saw the feature in the period."""
    users: int
    """People who used it."""
    adoption: float | None
    """users / exposed_users, when anyone saw it."""
    calls: int
    failed: int
    blocked: int
    accepted: int
    edited: int
    rejected: int
    helpful: int
    not_helpful: int
    cost_usd: Decimal
    revenue_inr: Decimal
    p50_ms: int | None
    p95_ms: int | None


class OperationsOut(BaseModel):
    days: int
    settings: AISettingsOut
    cost_usd: Decimal
    revenue_inr: Decimal
    features: list[FeatureOperations]
