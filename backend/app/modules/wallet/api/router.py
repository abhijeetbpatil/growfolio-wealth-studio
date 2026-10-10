import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.core.db import DbSession
from app.modules.wallet.application import service
from app.modules.wallet.domain.ledger import EntryKind
from app.modules.wallet.schemas.wallet import (
    AdminEntryCreate,
    AdminSummary,
    AdminWalletDetail,
    EntryOut,
    EntryPage,
    WalletPage,
    WalletSummary,
)
from app.platform.deps import Authenticated, CurrentUser, client_ip, require
from app.platform.rbac import Permission

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=64)]

router = APIRouter(prefix="/wallet", tags=["wallet"])


@router.get("", response_model=WalletSummary)
async def my_wallet(user: Authenticated, session: DbSession) -> WalletSummary:
    return await service.my_summary(session, user)


@router.get("/entries", response_model=EntryPage)
async def my_entries(
    user: Authenticated,
    session: DbSession,
    kind: EntryKind | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> EntryPage:
    return await service.my_entries(session, user, kind, limit, offset)


admin_router = APIRouter(prefix="/admin/wallets", tags=["admin"])
WalletAdmin = Annotated[CurrentUser, Depends(require(Permission.WALLET_MANAGE))]


@admin_router.get("", response_model=WalletPage)
async def list_wallets(
    session: DbSession,
    admin: WalletAdmin,
    q: Annotated[str | None, Query(max_length=100)] = None,
    tenant_id: uuid.UUID | None = None,
    funded_only: bool = False,
    limit: Limit = 25,
    offset: Offset = 0,
) -> WalletPage:
    return await service.list_wallets(session, admin, q, tenant_id, funded_only, limit, offset)


@admin_router.get("/summary", response_model=AdminSummary)
async def summary(session: DbSession, admin: WalletAdmin, tenant_id: uuid.UUID | None = None) -> AdminSummary:
    return await service.admin_summary(session, admin, tenant_id)


@admin_router.get("/export.csv", response_class=Response)
async def export(session: DbSession, admin: WalletAdmin, tenant_id: uuid.UUID | None = None) -> Response:
    body = await service.export_csv(session, admin, tenant_id)
    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="wallet-ledger-{date.today()}.csv"'},
    )


@admin_router.get("/{user_id}", response_model=AdminWalletDetail)
async def wallet_detail(user_id: uuid.UUID, session: DbSession, admin: WalletAdmin) -> AdminWalletDetail:
    return await service.admin_wallet(session, admin, user_id)


@admin_router.get("/{user_id}/entries", response_model=EntryPage)
async def wallet_entries(
    user_id: uuid.UUID,
    session: DbSession,
    admin: WalletAdmin,
    kind: EntryKind | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> EntryPage:
    return await service.admin_entries(session, admin, user_id, kind, limit, offset)


@admin_router.post("/{user_id}/entries", response_model=EntryOut, status_code=201)
async def post_entry(
    user_id: uuid.UUID,
    body: AdminEntryCreate,
    request: Request,
    session: DbSession,
    admin: WalletAdmin,
    idempotency_key: IdempotencyKey,
) -> EntryOut:
    return await service.admin_post(session, admin, user_id, body, idempotency_key, client_ip(request))
