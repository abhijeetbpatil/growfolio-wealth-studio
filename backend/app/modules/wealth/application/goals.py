import uuid
from dataclasses import asdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.profile.application.service import get_profile
from app.modules.wealth.application.common import audit, ensure_room, owned, today
from app.modules.wealth.domain import goals
from app.modules.wealth.domain.enums import GoalPriority, GoalType
from app.modules.wealth.infrastructure.models import Goal
from app.modules.wealth.schemas.goals import GoalCreate, GoalOut, GoalTemplateOut, GoalUpdate
from app.platform.deps import CurrentUser
from app.shared.errors import AppError
from app.shared.patching import patch

MAX_GOALS = 50
EMERGENCY_MONTHS = 6


def _goal_out(g: Goal) -> GoalOut:
    p = goals.progress(
        g.target_amount,
        g.current_amount,
        g.monthly_contribution,
        g.target_date,
        today(),
        g.expected_return_pct,
    )
    return GoalOut(
        id=g.id,
        goal_type=GoalType(g.goal_type),
        name=g.name,
        priority=GoalPriority(g.priority),
        target_amount=g.target_amount,
        current_amount=g.current_amount,
        monthly_contribution=g.monthly_contribution,
        expected_return_pct=g.expected_return_pct,
        target_date=g.target_date,
        notes=g.notes,
        updated_at=g.updated_at,
        **asdict(p),
    )


def _future(d: date) -> None:
    if d <= today():
        raise AppError("Target date must be in the future", code="invalid_target_date")


async def list_goals(session: AsyncSession, user: CurrentUser) -> list[GoalOut]:
    rows = await session.scalars(
        select(Goal).where(Goal.user_id == user.id).order_by(Goal.target_date, Goal.name)
    )
    return [_goal_out(g) for g in rows]


async def get_goal(session: AsyncSession, user: CurrentUser, goal_id: uuid.UUID) -> GoalOut:
    return _goal_out(await owned(session, Goal, user, goal_id, "Goal"))


async def templates(session: AsyncSession, user: CurrentUser) -> list[GoalTemplateOut]:
    """Starting points for new goals. The emergency fund is sized from the profile when it can be."""
    profile = await get_profile(session, user.id)
    now = today()
    out = []
    for t in goals.TEMPLATES:
        amount = t.target_amount
        if t.goal_type is GoalType.EMERGENCY_FUND and profile.monthly_expenses:
            amount = profile.monthly_expenses * EMERGENCY_MONTHS
        out.append(
            GoalTemplateOut(
                key=t.key,
                goal_type=t.goal_type,
                name=t.name,
                priority=t.priority,
                target_amount=amount,
                target_date=now.replace(year=now.year + t.years, day=min(now.day, 28)),
                description=t.description,
            )
        )
    return out


async def create_goal(session: AsyncSession, user: CurrentUser, body: GoalCreate) -> GoalOut:
    _future(body.target_date)
    await ensure_room(session, Goal, user, MAX_GOALS, "goals")
    g = Goal(user_id=user.id, tenant_id=user.tenant_id, **body.model_dump())
    session.add(g)
    await session.flush()
    audit(session, user, "goal.created", "goal", g.id, goal_type=g.goal_type)
    await session.commit()
    await session.refresh(g)
    return _goal_out(g)


async def update_goal(
    session: AsyncSession, user: CurrentUser, goal_id: uuid.UUID, body: GoalUpdate
) -> GoalOut:
    g = await owned(session, Goal, user, goal_id, "Goal")
    # An overdue goal keeps its date through other edits; only a new date has to be in the future.
    if body.target_date is not None and body.target_date != g.target_date:
        _future(body.target_date)
    fields = patch(g, body, nullable={"expected_return_pct", "notes"})
    audit(session, user, "goal.updated", "goal", g.id, fields=fields)
    await session.commit()
    await session.refresh(g)
    return _goal_out(g)


async def delete_goal(session: AsyncSession, user: CurrentUser, goal_id: uuid.UUID) -> None:
    g = await owned(session, Goal, user, goal_id, "Goal")
    audit(session, user, "goal.deleted", "goal", g.id, goal_type=g.goal_type)
    await session.delete(g)
    await session.commit()
