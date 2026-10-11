import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.ai.domain.explain import DriverKind
from app.modules.ai.domain.guardrails import DISCLAIMER
from app.modules.ai.schemas.explain import SubjectIn
from app.modules.ai.schemas.proposals import ProposalOut

WhatIfKind = Literal["goal", "tax", "calculator"]


class WhatIfIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: SubjectIn
    """A goal, a tax year or a calculator with its inputs. Figures are loaded or recomputed on the server."""
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]

    @model_validator(mode="after")
    def _kind(self) -> "WhatIfIn":
        if self.subject.kind not in ("goal", "tax", "calculator"):
            raise ValueError("What-if works for a goal, a tax year or a calculator")
        return self


# ---- What the model must return ------------------------------------------------------------


class ChangeDraft(BaseModel):
    field: str = Field(max_length=40, description="The name of a field from the list.")
    mode: Literal["set", "add"] = Field(
        "set", description="set: the new value. add: an amount to add (negative to take away)."
    )
    value: str = Field(
        max_length=40,
        description="A plain number as stated (9, 50000, -5000), a date YYYY-MM-DD, true/false or an option.",
    )


class VariantDraft(BaseModel):
    label: str = Field(max_length=60, description="A few words naming the scenario, e.g. Retire at 57.")
    changes: list[ChangeDraft] = Field(max_length=6)


class ScenarioDraft(BaseModel):
    variants: list[VariantDraft] = Field(
        default_factory=list, max_length=3, description="One per scenario the question asks to compare."
    )
    clarify: str | None = Field(
        None,
        max_length=300,
        description="A short question back when the question doesn't say what to change.",
    )


# ---- API --------------------------------------------------------------------------------------


class FigureOut(BaseModel):
    label: str
    value: Decimal | str
    kind: DriverKind
    change: Decimal | None = None
    """Against the baseline: after minus before. Empty for text and for figures that didn't move."""


class FieldChangeOut(BaseModel):
    field: str
    label: str
    before: Any
    after: Any
    kind: str


class ScenarioOut(BaseModel):
    label: str
    changes: list[FieldChangeOut]
    figures: list[FigureOut]
    """Worked out by the same Python as the page itself. The first figure is the one that matters most."""
    proposal: ProposalOut | None
    """Making this scenario real, for the person to confirm; empty when it can't be saved as it stands."""


class WhatIfOut(BaseModel):
    feature: str
    title: str
    baseline: list[FigureOut]
    variants: list[ScenarioOut]
    dropped: list[str]
    """Changes left out, and why: values not in the question, fields that can't change, invalid values."""
    clarify: str | None
    usage_id: uuid.UUID | None
    charged_inr: Decimal
    disclaimer: str = DISCLAIMER
