import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.modules.tax_planner.domain.rules import Regime
from app.modules.wealth.domain.goals import Status
from app.modules.wealth.domain.insurance import CoverStatus


class NetWorthCard(BaseModel):
    assets: Decimal
    liabilities: Decimal
    net_worth: Decimal
    change: Decimal | None
    """Change since the oldest snapshot in the last 30 days; null until there are two snapshots."""
    change_since: date | None


class CashFlowCard(BaseModel):
    monthly_income: Decimal | None
    monthly_expenses: Decimal | None
    monthly_surplus: Decimal | None
    savings_rate_pct: Decimal | None
    liquid_savings: Decimal
    """Cash and savings from the net worth tracker."""
    emergency_months: Decimal | None


class PortfolioCard(BaseModel):
    holdings: int
    invested: Decimal
    current_value: Decimal
    gain: Decimal
    gain_pct: Decimal | None
    xirr_pct: Decimal | None


class GoalLine(BaseModel):
    id: uuid.UUID
    name: str
    target_amount: Decimal
    progress_pct: Decimal
    target_date: date
    status: Status


class GoalsCard(BaseModel):
    total: int
    on_track: int
    """Achieved or on track."""
    top: list[GoalLine]
    """Up to three, highest priority and nearest date first."""


class CoverLine(BaseModel):
    policy_type: str
    status: CoverStatus
    gap: Decimal | None


class InsuranceCard(BaseModel):
    policies: int
    annual_premium: Decimal
    renewals_due: int
    cover: list[CoverLine]
    """Life and health only."""


class TaxCard(BaseModel):
    financial_year: str
    label: str
    saved: bool
    regime: Regime
    total_tax: Decimal
    """Under the chosen regime."""
    better: Regime | None
    best_saving: Decimal
    """Largest single saving the planner found."""


class DashboardOut(BaseModel):
    first_name: str
    profile_completion_pct: int
    net_worth: NetWorthCard
    cash_flow: CashFlowCard
    portfolio: PortfolioCard
    goals: GoalsCard
    insurance: InsuranceCard
    tax: TaxCard
