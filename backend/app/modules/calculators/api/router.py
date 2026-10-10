import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.db import DbSession
from app.modules.calculators.application import service
from app.modules.calculators.application.registry import CATALOGUE, REGISTRY, Calculator
from app.modules.calculators.domain.core import CalcResult
from app.modules.calculators.schemas.catalogue import CalculatorInfo
from app.modules.calculators.schemas.plans import PlanCreate, PlanOut, PlanSummary, PlanUpdate
from app.platform.deps import Authenticated

router = APIRouter(prefix="/calculators", tags=["calculators"])


@router.get("", response_model=list[CalculatorInfo])
async def list_calculators(_: Authenticated) -> list[CalculatorInfo]:
    return CATALOGUE


def _endpoint(c: Calculator) -> Callable[..., Awaitable[CalcResult]]:
    body_model = c.inputs

    async def calculate(body: body_model, _: Authenticated) -> CalcResult:  # type: ignore[valid-type]
        return service.run(c, body)

    return calculate


# One typed route per calculator, so the OpenAPI contract (and the generated client) knows every input.
for _c in REGISTRY.values():
    router.add_api_route(
        f"/{_c.key}",
        _endpoint(_c),
        methods=["POST"],
        response_model=CalcResult,
        summary=_c.name,
        description=_c.summary,
        operation_id=f"calculate_{_c.key.replace('-', '_')}",
    )


plans_router = APIRouter(prefix="/saved-plans", tags=["saved plans"])


@plans_router.get("", response_model=list[PlanSummary])
async def list_plans(
    user: Authenticated,
    session: DbSession,
    calculator: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PlanSummary]:
    plans = await service.list_plans(session, user, calculator, limit, offset)
    return [PlanSummary.model_validate(p) for p in plans]


@plans_router.post("", response_model=PlanOut, status_code=201)
async def create_plan(body: PlanCreate, user: Authenticated, session: DbSession) -> PlanOut:
    return PlanOut.model_validate(await service.create_plan(session, user, body))


@plans_router.get("/{plan_id}", response_model=PlanOut)
async def get_plan(plan_id: uuid.UUID, user: Authenticated, session: DbSession) -> PlanOut:
    return PlanOut.model_validate(await service.get_plan(session, user, plan_id))


@plans_router.patch("/{plan_id}", response_model=PlanOut)
async def update_plan(
    plan_id: uuid.UUID, body: PlanUpdate, user: Authenticated, session: DbSession
) -> PlanOut:
    return PlanOut.model_validate(await service.update_plan(session, user, plan_id, body))


@plans_router.delete("/{plan_id}", status_code=204)
async def delete_plan(plan_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await service.delete_plan(session, user, plan_id)
    return Response(status_code=204)
