import uuid

from fastapi import APIRouter, Response

from app.core.db import DbSession
from app.modules.inbox.application import service
from app.modules.inbox.schemas.inbox import InboxOut, InboxSettingsIn, InboxSettingsOut
from app.platform.deps import Authenticated

router = APIRouter(prefix="/inbox", tags=["inbox"])


@router.get("", response_model=InboxOut)
async def get_inbox(user: Authenticated, session: DbSession) -> InboxOut:
    return await service.inbox(session, user)


@router.post("/read-all", status_code=204)
async def read_all(user: Authenticated, session: DbSession) -> Response:
    await service.mark_all_read(session, user)
    return Response(status_code=204)


@router.post("/{notification_id}/read", status_code=204)
async def read(notification_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await service.mark_read(session, user, notification_id)
    return Response(status_code=204)


@router.post("/{notification_id}/dismiss", status_code=204)
async def dismiss(notification_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await service.dismiss(session, user, notification_id)
    return Response(status_code=204)


@router.put("/settings", response_model=InboxSettingsOut)
async def set_settings(body: InboxSettingsIn, user: Authenticated, session: DbSession) -> InboxSettingsOut:
    return await service.set_settings(session, user, body)
