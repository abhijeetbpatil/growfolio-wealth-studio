import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.calculators.domain.core import CalcResult

PlanName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class PlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calculator: str = Field(max_length=40)
    name: PlanName
    description: Description | None = None
    inputs: dict[str, Any]


class PlanUpdate(BaseModel):
    """PATCH: rename, re-describe, or change inputs (the result is recalculated on the server)."""

    model_config = ConfigDict(extra="forbid")

    name: PlanName | None = None
    description: Description | None = None
    inputs: dict[str, Any] | None = None


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    calculator: str
    name: str
    description: str | None
    inputs: dict[str, Any]
    result: CalcResult
    created_at: datetime
    updated_at: datetime


class PlanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    calculator: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
