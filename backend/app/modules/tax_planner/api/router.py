from typing import Annotated

from fastapi import APIRouter, Path, Response

from app.core.db import DbSession
from app.modules.tax_planner.application import service
from app.modules.tax_planner.schemas.tax import TaxComputeIn, TaxPlanIn, TaxPlanOut, TaxReport, TaxYearOut
from app.platform.deps import Authenticated

router = APIRouter(prefix="/tax", tags=["tax"])

FinancialYear = Annotated[str, Path(pattern=r"^\d{4}-\d{2}$", examples=["2026-27"])]


@router.get("/years", response_model=list[TaxYearOut])
async def tax_years(user: Authenticated) -> list[TaxYearOut]:
    return service.years()


@router.post("/compute", response_model=TaxReport)
async def compute_tax(body: TaxComputeIn, user: Authenticated) -> TaxReport:
    """Works out a report without saving anything, for what-if questions."""
    return service.compute(body)


@router.get("/plans/{financial_year}", response_model=TaxPlanOut)
async def get_tax_plan(financial_year: FinancialYear, user: Authenticated, session: DbSession) -> TaxPlanOut:
    """The saved plan, or a starting point from the profile when there isn't one yet (`saved` is false)."""
    return await service.get_plan(session, user, financial_year)


@router.put("/plans/{financial_year}", response_model=TaxPlanOut)
async def save_tax_plan(
    financial_year: FinancialYear, body: TaxPlanIn, user: Authenticated, session: DbSession
) -> TaxPlanOut:
    return await service.save_plan(session, user, financial_year, body)


@router.delete("/plans/{financial_year}", status_code=204)
async def delete_tax_plan(financial_year: FinancialYear, user: Authenticated, session: DbSession) -> Response:
    await service.delete_plan(session, user, financial_year)
    return Response(status_code=204)
