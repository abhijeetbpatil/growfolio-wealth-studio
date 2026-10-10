import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.wealth.domain.enums import GoalPriority, GoalType
from app.modules.wealth.domain.goals import Horizon, Status
from app.modules.wealth.schemas.common import Amount, AnyDate, Name, Notes, PositiveAmount, ReturnPct


class GoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_type: GoalType
    name: Name
    priority: GoalPriority = GoalPriority.MEDIUM
    target_amount: PositiveAmount
    current_amount: Amount = Decimal(0)
    monthly_contribution: Amount = Decimal(0)
    expected_return_pct: ReturnPct | None = None
    """Blank uses a default for the goal's horizon (6% short, 9% medium, 12% long)."""
    target_date: AnyDate
    notes: Notes | None = None


class GoalUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_type: GoalType | None = None
    name: Name | None = None
    priority: GoalPriority | None = None
    target_amount: PositiveAmount | None = None
    current_amount: Amount | None = None
    monthly_contribution: Amount | None = None
    expected_return_pct: ReturnPct | None = None
    target_date: AnyDate | None = None
    notes: Notes | None = None


class GoalOut(BaseModel):
    id: uuid.UUID
    goal_type: GoalType
    name: str
    priority: GoalPriority
    target_amount: Decimal
    current_amount: Decimal
    monthly_contribution: Decimal
    expected_return_pct: Decimal | None
    target_date: date
    notes: str | None
    updated_at: datetime
    # Derived
    progress_pct: Decimal
    months_left: int
    horizon: Horizon
    assumed_return_pct: Decimal
    projected_value: Decimal
    shortfall: Decimal
    required_monthly: Decimal
    status: Status


class GoalTemplateOut(BaseModel):
    key: str
    goal_type: GoalType
    name: str
    priority: GoalPriority
    target_amount: Decimal
    target_date: date
    description: str
