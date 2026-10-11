"""Schemas for the staff-facing AI features: what the model must return, and the API around it."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.marketplace.domain.enums import RecommendationKind

Line = Annotated[str, StringConstraints(max_length=300)]
Claims = Annotated[
    list[Line],
    Field(
        default_factory=list,
        max_length=8,
        description="Facts, figures, tax rules or dates in the text that an editor must check before "
        "publishing.",
    ),
]

# ---- What the models must return ------------------------------------------------------------


class PostDraft(BaseModel):
    title: str = Field(max_length=200)
    summary: str = Field(max_length=500, description="One or two sentences for the post list.")
    body: str = Field(max_length=20000, description="Markdown. Short sections with headings.")
    tags: list[Annotated[str, StringConstraints(max_length=30)]] = Field(max_length=8)
    claims_to_verify: Claims


class PickDraft(BaseModel):
    title: str = Field(max_length=160)
    summary: str = Field(max_length=600, description="What it is and who it suits, without naming it.")
    thesis: str = Field(max_length=2500, description="Why it fits now, from the research notes only.")
    risks: list[Line] = Field(max_length=6, description="What could go wrong. At least one.")
    exit_plan: str = Field(max_length=500, description="When to sell, switch or review.")
    horizon: str = Field(max_length=50, description="How long to hold, e.g. '3 to 5 years'.")
    claims_to_verify: Claims


class FaqSuggestionDraft(BaseModel):
    question: str = Field(max_length=300, description="A general question, as readers would ask it.")
    answer: str = Field(max_length=2000, description="A starting answer for the editor. Plain text.")
    category: str | None = Field(None, max_length=60, description="An existing section, or a new one.")
    asked: list[int] = Field(max_length=200, description="Numbers of the unanswered questions it covers.")
    claims_to_verify: Claims


class FaqSuggestionsDraft(BaseModel):
    suggestions: list[FaqSuggestionDraft] = Field(max_length=5)


class AuditQueryDraft(BaseModel):
    action: str | None = Field(
        None, max_length=64, description="One action from the list, or a prefix ending in '.'."
    )
    actor: str | None = Field(None, max_length=100, description="Part of the actor's email, or [email].")
    start: date | None = None
    end: date | None = None
    explanation: str = Field(max_length=300, description="One sentence on what the filters show.")


class AnswerDraft(BaseModel):
    answer: str = Field(max_length=3000, description="Plain text. Short paragraphs or simple lists.")
    follow_ups: list[Annotated[str, StringConstraints(max_length=120)]] = Field(
        default_factory=list, max_length=3
    )


# ---- API --------------------------------------------------------------------------------------


class FindingOut(BaseModel):
    code: str
    message: str
    excerpt: str | None


class AIResult(BaseModel):
    usage_id: uuid.UUID
    """Report what happened to it with POST /ai/events (accepted, edited, rejected, helpful...)."""
    charged_inr: Decimal


class PostDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    """Points to cover, audience, angle."""


class PostDraftOut(AIResult):
    draft: PostDraft
    findings: list[FindingOut]


class PickDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RecommendationKind
    instrument: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    notes: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=6000)]
    """The analyst's research notes. The write-up uses nothing else."""


class PickDraftOut(AIResult):
    draft: PickDraft
    findings: list[FindingOut]
    unverified: list[str]
    """Figures in the write-up that aren't in the notes."""


class AdminQuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class AuditFilters(BaseModel):
    """Query parameters for GET /admin/audit."""

    action: str | None
    actor: str | None
    start: date | None
    end: date | None


class AuditSearchOut(AIResult):
    filters: AuditFilters
    explanation: str
    dropped: list[str]
    """Parts of the suggestion that weren't valid filters and were left out."""


class SalesAnswerOut(AIResult):
    answer: str
    follow_ups: list[str]
    unverified: list[str]
    """Figures in the answer that don't appear in the sales data it looked at."""


class FaqSuggestionOut(BaseModel):
    question: str
    answer: str
    category: str | None
    question_ids: list[uuid.UUID]
    """The unanswered questions it covers; saving the FAQ with these takes them off the open list."""
    examples: list[str]
    """Up to three of those questions, as asked (scrubbed)."""
    claims_to_verify: list[str]
    findings: list[FindingOut]


class FaqSuggestionsOut(AIResult):
    suggestions: list[FaqSuggestionOut]
    """Most asked first. Nothing is saved: each becomes a hidden FAQ only when an editor saves it."""
