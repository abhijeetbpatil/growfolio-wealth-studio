from dataclasses import asdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.profile.application.service import get_profile
from app.modules.tax_planner.domain import advice
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import YEARS, AgeGroup, Regime, TaxYear, current_year
from app.modules.tax_planner.domain.tax import RegimeResult, marginal_rate_pct, rupees
from app.modules.tax_planner.infrastructure.models import TaxPlan
from app.modules.tax_planner.schemas.tax import (
    AdvanceTaxOut,
    HraOut,
    InstalmentOut,
    LineOut,
    RecommendationOut,
    RegimeOut,
    TaxComputeIn,
    TaxPlanIn,
    TaxPlanOut,
    TaxReport,
    TaxYearOut,
)
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import NotFound

PCT = Decimal("0.01")


def today() -> date:
    return date.today()


def tax_year(code: str) -> TaxYear:
    year = YEARS.get(code)
    if year is None:
        raise NotFound(f"Tax rules for FY {code} aren't available. Pick one of: {', '.join(YEARS)}")
    return year


def years() -> list[TaxYearOut]:
    current = current_year(today()).code
    return [
        TaxYearOut(
            code=y.code,
            label=y.label,
            statute=y.statute,
            starts=y.starts,
            ends=y.ends,
            is_current=y.code == current,
            hra_metro_cities=list(y.hra_metro_cities),
            limit_80c=y.limit_80c,
            limit_80ccd_1b=y.limit_80ccd_1b,
            limit_80d=y.limit_80d,
            limit_80d_senior=y.limit_80d_senior,
            ltcg_equity_exemption=y.ltcg_equity_exemption,
        )
        for y in YEARS.values()
    ]


def _regime_out(r: RegimeResult, i: TaxInputs, year: TaxYear) -> RegimeOut:
    return RegimeOut(
        regime=r.regime,
        gross_income=rupees(r.gross_income),
        income=[LineOut(**asdict(line)) for line in r.income],
        gross_total_income=rupees(r.gross_total_income),
        deductions=[LineOut(**asdict(d)) for d in r.deductions],
        total_deductions=sum((d.amount for d in r.deductions), Decimal(0)),
        total_income=rupees(r.total_income),
        tax=[LineOut(**asdict(line)) for line in r.tax],
        total_tax=r.total_tax,
        effective_rate_pct=r.effective_rate_pct.quantize(PCT, ROUND_HALF_UP),
        marginal_rate_pct=marginal_rate_pct(i, year, r.regime, r).quantize(PCT, ROUND_HALF_UP),
        hra=HraOut(**{k: rupees(v) if isinstance(v, Decimal) else v for k, v in asdict(r.hra).items()})
        if r.hra
        else None,
        notes=r.notes,
    )


def report(i: TaxInputs, year: TaxYear, regime: Regime) -> TaxReport:
    c = advice.compare(i, year)
    adv = advice.advance_tax(i, year, c.of(regime).total_tax, today())
    return TaxReport(
        financial_year=year.code,
        regime=regime,
        new=_regime_out(c.new, i, year),
        old=_regime_out(c.old, i, year),
        better=c.better,
        difference=c.difference,
        break_even_deductions=c.break_even_deductions,
        recommendations=[RecommendationOut(**asdict(r)) for r in advice.recommendations(i, year, c, regime)],
        advance_tax=AdvanceTaxOut(
            required=adv.required,
            reason=adv.reason,
            liability=adv.liability,
            paid=adv.paid,
            balance=adv.balance,
            instalments=[InstalmentOut(**asdict(x)) for x in adv.instalments],
        ),
    )


def compute(body: TaxComputeIn) -> TaxReport:
    return report(body.inputs, tax_year(body.financial_year), body.regime)


# ---- Saved plans ----------------------------------------------------------------------------


async def _row(session: AsyncSession, user: CurrentUser, code: str) -> TaxPlan | None:
    return await session.scalar(
        select(TaxPlan).where(TaxPlan.user_id == user.id, TaxPlan.financial_year == code)
    )


async def _suggested(session: AsyncSession, user: CurrentUser, year: TaxYear) -> TaxInputs:
    """A starting point from the profile. Only things the profile actually says are filled in."""
    p = await get_profile(session, user.id)
    age = AgeGroup.UNDER_60
    if p.birth_year:
        # Age during the year; only the birth year is known, so the year's first calendar year decides.
        years_old = year.starts.year - p.birth_year
        age = AgeGroup.SUPER_SENIOR if years_old >= 80 else AgeGroup.SENIOR if years_old >= 60 else age
    city = (p.city or "").casefold()
    return TaxInputs(
        age_group=age,
        salary=rupees(p.monthly_income * 12)
        if p.employment_type == "salaried" and p.monthly_income
        else Decimal(0),
        metro=bool(city) and any(m.casefold() in city for m in year.hra_metro_cities),
    )


def _plan_out(code: str, regime: Regime, inputs: TaxInputs, row: TaxPlan | None) -> TaxPlanOut:
    return TaxPlanOut(
        financial_year=code,
        saved=row is not None,
        regime=regime,
        inputs=inputs,
        updated_at=row.updated_at if row else None,
        report=report(inputs, tax_year(code), regime),
    )


async def get_plan(session: AsyncSession, user: CurrentUser, code: str) -> TaxPlanOut:
    year = tax_year(code)
    row = await _row(session, user, code)
    if row is None:
        return _plan_out(code, Regime.NEW, await _suggested(session, user, year), None)
    return _plan_out(code, Regime(row.regime), TaxInputs.model_validate(row.inputs), row)


async def save_plan(session: AsyncSession, user: CurrentUser, code: str, body: TaxPlanIn) -> TaxPlanOut:
    tax_year(code)
    row = await _row(session, user, code)
    inputs = body.inputs.model_dump(mode="json")
    if row is None:
        row = TaxPlan(
            user_id=user.id, tenant_id=user.tenant_id, financial_year=code, regime=body.regime, inputs=inputs
        )
        session.add(row)
        action = "tax_plan.created"
    else:
        row.regime, row.inputs = body.regime, inputs
        action = "tax_plan.updated"
    await session.flush()
    # Year and regime only: the audit trail never holds income or deduction figures.
    record(
        session,
        action,
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="tax_plan",
        entity_id=row.id,
        data={"financial_year": code, "regime": body.regime.value},
    )
    await session.commit()
    await session.refresh(row)
    return _plan_out(code, body.regime, body.inputs, row)


async def delete_plan(session: AsyncSession, user: CurrentUser, code: str) -> None:
    tax_year(code)
    row = await _row(session, user, code)
    if row is None:
        raise NotFound("No saved tax plan for that year")
    record(
        session,
        "tax_plan.deleted",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="tax_plan",
        entity_id=row.id,
        data={"financial_year": code},
    )
    await session.delete(row)
    await session.commit()
