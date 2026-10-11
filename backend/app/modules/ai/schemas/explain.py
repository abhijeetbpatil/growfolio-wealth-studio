import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.ai.domain.explain import DriverKind
from app.modules.ai.domain.guardrails import DISCLAIMER

SubjectKind = Literal["net_worth", "portfolio", "goal", "insurance", "tax", "calculator", "pick"]
"""A pick (a Smart Pick the person bought) can be asked about, not explained: it has no figures to narrate."""


class SubjectIn(BaseModel):
    """What the person is looking at. Figures are never sent: the server loads or recomputes them."""

    model_config = ConfigDict(extra="forbid")

    kind: SubjectKind
    id: Annotated[str, StringConstraints(max_length=40)] | None = None
    """The goal's id, the financial year (e.g. "2026-27", blank for the current one) or the calculator key."""
    inputs: dict[str, Any] | None = Field(default=None, max_length=40)
    """Calculator only: the inputs to re-run it with."""

    @model_validator(mode="after")
    def _needs(self) -> "SubjectIn":
        if self.kind in ("goal", "calculator", "pick") and not self.id:
            raise ValueError(f"id is required for {self.kind}")
        if self.inputs is not None and self.kind != "calculator":
            raise ValueError("inputs are for calculators only")
        return self


# ---- What the model must return ------------------------------------------------------------

Line = Annotated[str, StringConstraints(max_length=300)]


class ExplanationDraft(BaseModel):
    summary: str = Field(max_length=600, description="Two or three plain sentences: what the result means.")
    steps: list[Line] = Field(
        max_length=6, description="How the result comes about, one short step each, using the drivers."
    )
    caveats: list[Line] = Field(
        default_factory=list, max_length=3, description="Assumptions or limits worth knowing."
    )


# ---- API --------------------------------------------------------------------------------------


class DriverOut(BaseModel):
    label: str
    value: Decimal | str
    kind: DriverKind


class ExplainOut(BaseModel):
    feature: str
    title: str
    summary: str
    steps: list[str]
    caveats: list[str]
    drivers: list[DriverOut]
    """Worked out in Python, not by the model."""
    unverified: list[str]
    """Figures in the explanation that aren't among the subject's figures."""
    usage_id: uuid.UUID | None
    """The AI result to rate with POST /ai/events."""
    cached: bool
    """The figures haven't changed since this was written, so it was reused at no charge."""
    charged_inr: Decimal
    disclaimer: str = DISCLAIMER
