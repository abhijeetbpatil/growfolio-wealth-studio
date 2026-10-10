from fastapi import APIRouter

from app.core.db import DbSession
from app.modules.profile.application import service
from app.modules.profile.schemas.profile import ProfileOut, ProfileUpdate
from app.platform.deps import Authenticated

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
async def get_profile(user: Authenticated, session: DbSession) -> ProfileOut:
    return await service.get_profile(session, user.id)


@router.patch("", response_model=ProfileOut)
async def update_profile(body: ProfileUpdate, user: Authenticated, session: DbSession) -> ProfileOut:
    return await service.update_profile(session, user.id, body)
