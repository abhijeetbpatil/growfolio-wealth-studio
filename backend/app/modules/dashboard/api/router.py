from fastapi import APIRouter

from app.core.db import DbSession
from app.modules.dashboard.application.service import overview
from app.modules.dashboard.schemas.dashboard import DashboardOut
from app.platform.deps import Authenticated

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
async def get_dashboard(user: Authenticated, session: DbSession) -> DashboardOut:
    out, _ = await overview(session, user)
    return out
