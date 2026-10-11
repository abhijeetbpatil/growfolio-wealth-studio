"""Schemas for the features that help a person find their way: the help bot (C8) and calculator
routing (C2)."""

import uuid
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.ai.domain.guardrails import DISCLAIMER
from app.modules.content.schemas.content import HelpHit

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question


# ---- What the models must return ------------------------------------------------------------


class HelpDraft(BaseModel):
    answered: bool = Field(description="False when the help pages don't answer the question.")
    answer: str = Field(
        "", max_length=1200, description="Two to four plain sentences from the help pages; empty if not."
    )
    sources: list[int] = Field(
        default_factory=list, max_length=3, description="Numbers of the help pages the answer uses."
    )


class RouteDraft(BaseModel):
    key: str | None = Field(None, max_length=40, description="The calculator's key, or empty.")
    reason: str = Field("", max_length=300, description="One sentence on why it answers the question.")
    inputs: dict[str, Any] = Field(
        default_factory=dict,
        description="Field name to value, only for values the question or profile states.",
    )
    alternatives: list[Annotated[str, StringConstraints(max_length=40)]] = Field(
        default_factory=list, max_length=2, description="Up to two other calculator keys worth trying."
    )
    clarify: str | None = Field(
        None, max_length=300, description="A short question back when the question is too vague."
    )


# ---- API --------------------------------------------------------------------------------------


class HelpAnswerOut(BaseModel):
    answered: bool
    answer: str | None
    sources: list[HelpHit]
    """The help pages the answer is taken from; always at least one when answered."""
    unverified: list[str]
    """Figures in the answer that aren't in the pages it cites."""
    usage_id: uuid.UUID | None
    """None when nothing matched, so no AI ran."""
    charged_inr: Decimal
    disclaimer: str = DISCLAIMER


class CalculatorRef(BaseModel):
    key: str
    name: str


class RouteOut(BaseModel):
    calculator: CalculatorRef | None
    reason: str
    inputs: dict[str, Any]
    """Values to start the calculator with, checked against its fields. The rest keep their defaults."""
    dropped: list[str]
    """Values left out: not stated in the question or profile, or not valid for the calculator."""
    alternatives: list[CalculatorRef]
    clarify: str | None
    """Set when the question was too vague to pick one."""
    usage_id: uuid.UUID
    charged_inr: Decimal
