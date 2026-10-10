"""One read across every tracker. Each figure comes from the module that owns it; none is recomputed."""

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.dashboard.domain.signals import Facts, fund_months, savings_rate_pct
from app.modules.dashboard.schemas.dashboard import (
    CashFlowCard,
    CoverLine,
    DashboardOut,
    GoalLine,
    GoalsCard,
    InsuranceCard,
    NetWorthCard,
    PortfolioCard,
    TaxCard,
)
from app.modules.profile.application.service import get_profile
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.rules import current_year
from app.modules.wealth.application import goals, insurance, networth, portfolio
from app.modules.wealth.domain.enums import NetWorthCategory
from app.platform.deps import CurrentUser

_PRIORITY = {"high": 0, "medium": 1, "low": 2}


async def overview(session: AsyncSession, user: CurrentUser) -> tuple[DashboardOut, Facts]:
    """The dashboard, plus the facts the health signals and the AI read. One session, so reads run in turn."""
    profile = await get_profile(session, user.id)
    nw = await networth.get_net_worth(session, user)
    history = await networth.history(session, user, 30)
    pf = await portfolio.get_portfolio(session, user)
    gl = await goals.list_goals(session, user)
    ins = await insurance.get_insurance(session, user)
    year = current_year(tax.today())
    plan = await tax.get_plan(session, user, year.code)

    liquid = sum((c.amount for c in nw.breakdown if c.category == NetWorthCategory.CASH), Decimal(0))
    first = history[0] if history and history[0].as_of < tax.today() else None
    due = sum(p.renewal_status in ("due", "expired") for p in ins.policies)
    cover = {str(c.policy_type): c for c in ins.cover}
    chosen = plan.report.new if plan.regime == "new" else plan.report.old
    best_saving = max((r.saving for r in plan.report.recommendations), default=Decimal(0))
    ranked = sorted(gl, key=lambda g: (g.status == "achieved", _PRIORITY[g.priority], g.target_date))

    facts = Facts(
        profile_completion_pct=profile.completion_pct,
        monthly_income=profile.monthly_income,
        monthly_expenses=profile.monthly_expenses,
        liquid_savings=liquid,
        assets=nw.assets,
        liabilities=nw.liabilities,
        holdings=len(pf.holdings),
        goals_total=len(gl),
        goals_behind=sum(g.status == "behind" for g in gl),
        goals_overdue=sum(g.status == "overdue" for g in gl),
        life_cover=cover["life"].status if "life" in cover else "none",
        health_cover=cover["health"].status if "health" in cover else "none",
        renewals_due=due,
        tax_saving=best_saving,
    )
    out = DashboardOut(
        first_name=profile.first_name,
        profile_completion_pct=profile.completion_pct,
        net_worth=NetWorthCard(
            assets=nw.assets,
            liabilities=nw.liabilities,
            net_worth=nw.net_worth,
            change=nw.net_worth - first.net_worth if first else None,
            change_since=first.as_of if first else None,
        ),
        cash_flow=CashFlowCard(
            monthly_income=profile.monthly_income,
            monthly_expenses=profile.monthly_expenses,
            monthly_surplus=profile.monthly_surplus,
            savings_rate_pct=savings_rate_pct(facts),
            liquid_savings=liquid,
            emergency_months=fund_months(facts),
        ),
        portfolio=PortfolioCard(
            holdings=len(pf.holdings),
            invested=pf.invested,
            current_value=pf.current_value,
            gain=pf.gain,
            gain_pct=pf.gain_pct,
            xirr_pct=pf.xirr_pct,
        ),
        goals=GoalsCard(
            total=len(gl),
            on_track=sum(g.status in ("achieved", "on_track") for g in gl),
            top=[
                GoalLine(
                    id=g.id,
                    name=g.name,
                    target_amount=g.target_amount,
                    progress_pct=g.progress_pct,
                    target_date=g.target_date,
                    status=g.status,
                )
                for g in ranked[:3]
            ],
        ),
        insurance=InsuranceCard(
            policies=len(ins.policies),
            annual_premium=ins.annual_premium,
            renewals_due=due,
            cover=[
                CoverLine(policy_type=k, status=cover[k].status, gap=cover[k].gap)
                for k in ("life", "health")
                if k in cover
            ],
        ),
        tax=TaxCard(
            financial_year=year.code,
            label=year.label,
            saved=plan.saved,
            regime=plan.regime,
            total_tax=chosen.total_tax,
            better=plan.report.better,
            best_saving=best_saving,
        ),
    )
    return out, facts
