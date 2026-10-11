import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.ai.domain.guardrails import DISCLAIMER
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
    disclaimer: str = DISCLAIMER


# ---- Admin ----------------------------------------------------------------------------------


class UsageLine(BaseModel):
    key: str
    calls: int
    failed: int
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class UsageDay(BaseModel):
    day: date
    calls: int
    cost_usd: Decimal


class UsageOut(BaseModel):
    days: int
    total: UsageLine
    by_purpose: list[UsageLine]
    by_model: list[UsageLine]
    by_day: list[UsageDay]
