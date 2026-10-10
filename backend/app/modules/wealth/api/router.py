import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.db import DbSession
from app.modules.wealth.application import goals, insurance, networth, portfolio
from app.modules.wealth.schemas.goals import GoalCreate, GoalOut, GoalTemplateOut, GoalUpdate
from app.modules.wealth.schemas.insurance import InsuranceOut, PolicyCreate, PolicyOut, PolicyUpdate
from app.modules.wealth.schemas.networth import ItemCreate, ItemOut, ItemUpdate, NetWorthOut, SnapshotOut
from app.modules.wealth.schemas.portfolio import HoldingCreate, HoldingOut, HoldingUpdate, PortfolioOut
from app.platform.deps import Authenticated

# ---- Net worth ------------------------------------------------------------------------------

net_worth_router = APIRouter(prefix="/net-worth", tags=["net worth"])


@net_worth_router.get("", response_model=NetWorthOut)
async def get_net_worth(user: Authenticated, session: DbSession) -> NetWorthOut:
    return await networth.get_net_worth(session, user)


@net_worth_router.get("/history", response_model=list[SnapshotOut])
async def net_worth_history(
    user: Authenticated, session: DbSession, days: Annotated[int, Query(ge=1, le=3660)] = 365
) -> list[SnapshotOut]:
    return await networth.history(session, user, days)


@net_worth_router.post("/items", response_model=ItemOut, status_code=201)
async def create_item(body: ItemCreate, user: Authenticated, session: DbSession) -> ItemOut:
    return await networth.create_item(session, user, body)


@net_worth_router.patch("/items/{item_id}", response_model=ItemOut)
async def update_item(
    item_id: uuid.UUID, body: ItemUpdate, user: Authenticated, session: DbSession
) -> ItemOut:
    return await networth.update_item(session, user, item_id, body)


@net_worth_router.delete("/items/{item_id}", status_code=204)
async def delete_item(item_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await networth.delete_item(session, user, item_id)
    return Response(status_code=204)


# ---- Portfolio ------------------------------------------------------------------------------

portfolio_router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@portfolio_router.get("", response_model=PortfolioOut)
async def get_portfolio(user: Authenticated, session: DbSession) -> PortfolioOut:
    return await portfolio.get_portfolio(session, user)


@portfolio_router.post("/holdings", response_model=HoldingOut, status_code=201)
async def create_holding(body: HoldingCreate, user: Authenticated, session: DbSession) -> HoldingOut:
    return await portfolio.create_holding(session, user, body)


@portfolio_router.patch("/holdings/{holding_id}", response_model=HoldingOut)
async def update_holding(
    holding_id: uuid.UUID, body: HoldingUpdate, user: Authenticated, session: DbSession
) -> HoldingOut:
    return await portfolio.update_holding(session, user, holding_id, body)


@portfolio_router.delete("/holdings/{holding_id}", status_code=204)
async def delete_holding(holding_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await portfolio.delete_holding(session, user, holding_id)
    return Response(status_code=204)


# ---- Goals ----------------------------------------------------------------------------------

goals_router = APIRouter(prefix="/goals", tags=["goals"])


@goals_router.get("", response_model=list[GoalOut])
async def list_goals(user: Authenticated, session: DbSession) -> list[GoalOut]:
    return await goals.list_goals(session, user)


@goals_router.get("/templates", response_model=list[GoalTemplateOut])
async def goal_templates(user: Authenticated, session: DbSession) -> list[GoalTemplateOut]:
    return await goals.templates(session, user)


@goals_router.post("", response_model=GoalOut, status_code=201)
async def create_goal(body: GoalCreate, user: Authenticated, session: DbSession) -> GoalOut:
    return await goals.create_goal(session, user, body)


@goals_router.get("/{goal_id}", response_model=GoalOut)
async def get_goal(goal_id: uuid.UUID, user: Authenticated, session: DbSession) -> GoalOut:
    return await goals.get_goal(session, user, goal_id)


@goals_router.patch("/{goal_id}", response_model=GoalOut)
async def update_goal(
    goal_id: uuid.UUID, body: GoalUpdate, user: Authenticated, session: DbSession
) -> GoalOut:
    return await goals.update_goal(session, user, goal_id, body)


@goals_router.delete("/{goal_id}", status_code=204)
async def delete_goal(goal_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await goals.delete_goal(session, user, goal_id)
    return Response(status_code=204)


# ---- Insurance ------------------------------------------------------------------------------

insurance_router = APIRouter(prefix="/insurance", tags=["insurance"])


@insurance_router.get("", response_model=InsuranceOut)
async def get_insurance(user: Authenticated, session: DbSession) -> InsuranceOut:
    return await insurance.get_insurance(session, user)


@insurance_router.post("/policies", response_model=PolicyOut, status_code=201)
async def create_policy(body: PolicyCreate, user: Authenticated, session: DbSession) -> PolicyOut:
    return await insurance.create_policy(session, user, body)


@insurance_router.patch("/policies/{policy_id}", response_model=PolicyOut)
async def update_policy(
    policy_id: uuid.UUID, body: PolicyUpdate, user: Authenticated, session: DbSession
) -> PolicyOut:
    return await insurance.update_policy(session, user, policy_id, body)


@insurance_router.delete("/policies/{policy_id}", status_code=204)
async def delete_policy(policy_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await insurance.delete_policy(session, user, policy_id)
    return Response(status_code=204)
