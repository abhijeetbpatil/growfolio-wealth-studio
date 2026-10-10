import uuid
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.calculators.application.registry import REGISTRY, Calculator
from app.modules.calculators.domain.core import CalcInput, CalcResult, CalculationError
from app.modules.calculators.infrastructure.models import SavedPlan
from app.modules.calculators.schemas.plans import PlanCreate, PlanUpdate
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import AppError, Conflict, NotFound

MAX_PLANS_PER_USER = 200


def calculator(key: str) -> Calculator:
    c = REGISTRY.get(key)
    if c is None:
        raise NotFound(f"Unknown calculator: {key}")
    return c


def run(c: Calculator, inputs: CalcInput) -> CalcResult:
    try:
        return c.run(inputs)
    except CalculationError as e:
        raise AppError(str(e), code="calculation_error") from e


def run_raw(c: Calculator, raw: dict[str, Any]) -> tuple[CalcInput, CalcResult]:
    """Validates submitted inputs exactly like the calculator's own endpoint would."""
    try:
        inputs = c.inputs.model_validate(raw)
    except ValidationError as e:
        raise RequestValidationError(
            [
                {"loc": ("body", "inputs", *err["loc"]), "msg": err["msg"], "type": err["type"]}
                for err in e.errors()
            ]
        ) from e
    return inputs, run(c, inputs)


async def _owned(session: AsyncSession, user: CurrentUser, plan_id: uuid.UUID) -> SavedPlan:
    plan = await session.get(SavedPlan, plan_id)
    # Another user's plan looks exactly like a missing one.
    if plan is None or plan.user_id != user.id:
        raise NotFound("Plan not found")
    return plan


async def list_plans(
    session: AsyncSession, user: CurrentUser, calculator_key: str | None, limit: int, offset: int
) -> list[SavedPlan]:
    stmt = select(SavedPlan).where(SavedPlan.user_id == user.id)
    if calculator_key:
        stmt = stmt.where(SavedPlan.calculator == calculator_key)
    rows = await session.scalars(stmt.order_by(SavedPlan.updated_at.desc()).limit(limit).offset(offset))
    return list(rows)


async def get_plan(session: AsyncSession, user: CurrentUser, plan_id: uuid.UUID) -> SavedPlan:
    return await _owned(session, user, plan_id)


async def create_plan(session: AsyncSession, user: CurrentUser, body: PlanCreate) -> SavedPlan:
    c = calculator(body.calculator)
    inputs, result = run_raw(c, body.inputs)
    count = await session.scalar(select(func.count()).where(SavedPlan.user_id == user.id))
    if (count or 0) >= MAX_PLANS_PER_USER:
        raise Conflict(f"You can keep up to {MAX_PLANS_PER_USER} saved plans. Delete some to save more.")
    plan = SavedPlan(
        user_id=user.id,
        tenant_id=user.tenant_id,
        calculator=c.key,
        name=body.name,
        description=body.description,
        inputs=inputs.model_dump(mode="json"),
        result=result.model_dump(mode="json"),
    )
    session.add(plan)
    await session.flush()
    _audit(session, user, "plan.created", plan)
    await session.commit()
    return plan


async def update_plan(
    session: AsyncSession, user: CurrentUser, plan_id: uuid.UUID, body: PlanUpdate
) -> SavedPlan:
    plan = await _owned(session, user, plan_id)
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes:
        if changes["name"] is None:
            raise AppError("Name cannot be empty", code="invalid_name")
        plan.name = changes["name"]
    if "description" in changes:
        plan.description = changes["description"]
    if changes.get("inputs") is not None:
        inputs, result = run_raw(calculator(plan.calculator), changes["inputs"])
        plan.inputs, plan.result = inputs.model_dump(mode="json"), result.model_dump(mode="json")
    _audit(session, user, "plan.updated", plan, fields=sorted(changes))
    await session.commit()
    await session.refresh(plan)
    return plan


async def delete_plan(session: AsyncSession, user: CurrentUser, plan_id: uuid.UUID) -> None:
    plan = await _owned(session, user, plan_id)
    _audit(session, user, "plan.deleted", plan)
    await session.delete(plan)
    await session.commit()


def _audit(session: AsyncSession, user: CurrentUser, action: str, plan: SavedPlan, **data: Any) -> None:
    record(
        session,
        action,
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="saved_plan",
        entity_id=plan.id,
        data={"calculator": plan.calculator, **data},
    )
