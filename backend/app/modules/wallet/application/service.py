"""Wallet use cases. Every balance change goes through `post_entry` on a wallet row locked FOR UPDATE,
so concurrent checkouts and admin entries serialise per wallet and the balance can't go negative."""

import csv
import io
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, Select, case, func, or_, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.wallet.domain.ledger import EntryKind, LedgerError, Overdraft, movement, new_reference
from app.modules.wallet.infrastructure.models import Wallet, WalletEntry
from app.modules.wallet.schemas.wallet import (
    AdminEntryCreate,
    AdminSummary,
    AdminWalletDetail,
    EntryOut,
    EntryPage,
    WalletPage,
    WalletRow,
    WalletSummary,
)
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.identity.models import User
from app.platform.rbac import Role, scoped_tenant
from app.shared.errors import AppError, Forbidden, NotFound

EXPORT_LIMIT = 50_000
ZERO = Decimal(0)


async def lock_wallet(session: AsyncSession, user_id: uuid.UUID, tenant_id: uuid.UUID) -> Wallet:
    """The user's wallet, created on first use, locked until the transaction ends."""
    await session.execute(
        insert(Wallet)
        .values(id=uuid.uuid4(), user_id=user_id, tenant_id=tenant_id)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    wallet = await session.scalar(
        select(Wallet)
        .where(Wallet.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert wallet is not None
    return wallet


def post_entry(
    session: AsyncSession,
    wallet: Wallet,
    kind: EntryKind,
    value: Decimal,
    description: str,
    *,
    actor_id: uuid.UUID | None = None,
    idempotency_key: str | None = None,
) -> WalletEntry:
    """Appends an entry to a wallet locked by `lock_wallet`. Raises AppError for an overdraft or no-op."""
    try:
        move = movement(kind, value, wallet.balance)
    except Overdraft as e:
        raise AppError(str(e), code="insufficient_funds") from e
    except LedgerError as e:
        raise AppError(str(e), code="invalid_amount") from e
    wallet.balance = move.balance_after
    entry = WalletEntry(
        id=uuid.uuid4(),
        wallet_id=wallet.id,
        user_id=wallet.user_id,
        tenant_id=wallet.tenant_id,
        # ponytail: a reference collision (~1 in 10^11 per pair) fails the insert; retry if volume grows.
        reference=new_reference(),
        kind=kind,
        amount=move.amount,
        balance_after=move.balance_after,
        description=description,
        actor_id=actor_id,
        idempotency_key=idempotency_key,
    )
    session.add(entry)
    return entry


def _totals(where: ColumnElement[bool]) -> Select[Decimal, Decimal, int]:
    return select(
        func.coalesce(func.sum(case((WalletEntry.amount > 0, WalletEntry.amount))), ZERO),
        func.coalesce(func.sum(case((WalletEntry.amount < 0, -WalletEntry.amount))), ZERO),
        func.count(WalletEntry.id),
    ).where(where)


async def _summary(session: AsyncSession, user_id: uuid.UUID) -> WalletSummary:
    balance = await session.scalar(select(Wallet.balance).where(Wallet.user_id == user_id))
    credits, debits, count = (await session.execute(_totals(WalletEntry.user_id == user_id))).one()
    return WalletSummary(
        balance=balance or ZERO, total_credits=credits, total_debits=debits, entry_count=count
    )


async def _entries(
    session: AsyncSession, user_id: uuid.UUID, kind: EntryKind | None, limit: int, offset: int
) -> EntryPage:
    stmt = select(WalletEntry).where(WalletEntry.user_id == user_id)
    if kind:
        stmt = stmt.where(WalletEntry.kind == kind)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(
        stmt.order_by(WalletEntry.created_at.desc(), WalletEntry.id).limit(limit).offset(offset)
    )
    return EntryPage(items=[EntryOut.model_validate(r) for r in rows], total=total)


# ---- The user's own wallet ------------------------------------------------------------------


async def my_summary(session: AsyncSession, user: CurrentUser) -> WalletSummary:
    return await _summary(session, user.id)


async def my_entries(
    session: AsyncSession, user: CurrentUser, kind: EntryKind | None, limit: int, offset: int
) -> EntryPage:
    return await _entries(session, user.id, kind, limit, offset)


# ---- Admin ----------------------------------------------------------------------------------


def _scope(admin: CurrentUser, tenant_id: uuid.UUID | None) -> uuid.UUID | None:
    return scoped_tenant(admin.role, admin.tenant_id, tenant_id)


def _row_stmt() -> Select[uuid.UUID, str, str, str, Decimal, datetime]:
    return select(
        User.id, User.email, User.first_name, User.last_name, Wallet.balance, Wallet.updated_at
    ).outerjoin(Wallet, Wallet.user_id == User.id)


def _row(
    uid: uuid.UUID, email: str, first: str, last: str, balance: Decimal | None, updated: datetime | None
) -> WalletRow:
    return WalletRow(
        user_id=uid,
        email=email,
        first_name=first,
        last_name=last,
        balance=balance or ZERO,
        updated_at=updated,
    )


async def list_wallets(
    session: AsyncSession,
    admin: CurrentUser,
    q: str | None,
    tenant_id: uuid.UUID | None,
    funded_only: bool,
    limit: int,
    offset: int,
) -> WalletPage:
    """Every user in scope, with or without a wallet: admins fund users who have never had one."""
    stmt = _row_stmt()
    if (tid := _scope(admin, tenant_id)) is not None:
        stmt = stmt.where(User.tenant_id == tid)
    if funded_only:
        stmt = stmt.where(Wallet.balance > 0)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(User.email.like(like), func.lower(User.first_name + " " + User.last_name).like(like))
        )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(
        stmt.order_by(Wallet.balance.desc().nulls_last(), User.email).limit(limit).offset(offset)
    )
    return WalletPage(items=[_row(*r) for r in rows], total=total)


async def admin_summary(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None
) -> AdminSummary:
    tid = _scope(admin, tenant_id)
    wallets = select(
        func.coalesce(func.sum(Wallet.balance), ZERO), func.count(Wallet.id).filter(Wallet.balance > 0)
    )
    if tid is not None:
        wallets = wallets.where(Wallet.tenant_id == tid)
    total_balance, funded = (await session.execute(wallets)).one()
    credits, debits, count = (
        await session.execute(_totals(WalletEntry.tenant_id == tid if tid else true()))
    ).one()
    return AdminSummary(
        total_balance=total_balance,
        funded_wallets=funded,
        entry_count=count,
        total_credits=credits,
        total_debits=debits,
    )


async def _target(session: AsyncSession, admin: CurrentUser, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    # Out-of-tenant users look missing so tenant admins can't probe other tenants.
    if user is None or (admin.role != Role.SUPER_ADMIN and user.tenant_id != admin.tenant_id):
        raise NotFound("User not found")
    return user


async def admin_wallet(session: AsyncSession, admin: CurrentUser, user_id: uuid.UUID) -> AdminWalletDetail:
    user = await _target(session, admin, user_id)
    row = (await session.execute(_row_stmt().where(User.id == user.id))).one()
    return AdminWalletDetail(wallet=_row(*row), summary=await _summary(session, user.id))


async def admin_entries(
    session: AsyncSession,
    admin: CurrentUser,
    user_id: uuid.UUID,
    kind: EntryKind | None,
    limit: int,
    offset: int,
) -> EntryPage:
    user = await _target(session, admin, user_id)
    return await _entries(session, user.id, kind, limit, offset)


async def admin_post(
    session: AsyncSession,
    admin: CurrentUser,
    user_id: uuid.UUID,
    body: AdminEntryCreate,
    idempotency_key: str,
    ip: str | None,
) -> EntryOut:
    """A manual credit, debit or adjustment. Replaying the same Idempotency-Key returns the first entry."""
    user = await _target(session, admin, user_id)
    # Separation of duties: nobody moves money in their own wallet, super admins included.
    if user.id == admin.id:
        raise Forbidden("You can't move money in your own wallet. Ask another admin.", code="own_wallet")
    wallet = await lock_wallet(session, user.id, user.tenant_id)
    # Checked under the wallet lock, so a concurrent retry waits and then sees the first attempt.
    existing = await session.scalar(
        select(WalletEntry).where(
            WalletEntry.wallet_id == wallet.id, WalletEntry.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        replay = EntryOut.model_validate(existing)
        await session.rollback()  # release the lock; nothing to write
        return replay
    entry = post_entry(
        session,
        wallet,
        EntryKind(body.kind),
        body.amount,
        body.reason,
        actor_id=admin.id,
        idempotency_key=idempotency_key,
    )
    record(
        session,
        f"wallet.{body.kind}",
        actor_id=admin.id,
        tenant_id=user.tenant_id,
        entity_type="wallet_entry",
        entity_id=entry.id,
        data={"user_id": str(user.id), "reference": entry.reference},
        ip=ip,
    )
    await session.commit()
    await session.refresh(entry)
    return EntryOut.model_validate(entry)


def _cell(value: str) -> str:
    """Neutralises spreadsheet formulas in free text (CSV injection)."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


async def export_csv(session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None) -> str:
    stmt = (
        select(
            WalletEntry.reference,
            WalletEntry.created_at,
            User.email,
            User.first_name,
            User.last_name,
            WalletEntry.kind,
            WalletEntry.amount,
            WalletEntry.balance_after,
            WalletEntry.description,
        )
        .join(User, User.id == WalletEntry.user_id)
        .order_by(WalletEntry.created_at.desc())
        .limit(EXPORT_LIMIT)
    )
    if (tid := _scope(admin, tenant_id)) is not None:
        stmt = stmt.where(WalletEntry.tenant_id == tid)
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["Reference", "Date", "Email", "Name", "Type", "Amount", "Balance after", "Description"])
    for ref, created, email, first, last, kind, amount, after, desc in await session.execute(stmt):
        out.writerow(
            [
                ref,
                created.isoformat(),
                _cell(email),
                _cell(f"{first} {last}"),
                kind,
                amount,
                after,
                _cell(desc),
            ]
        )
    record(
        session,
        "wallet.exported",
        actor_id=admin.id,
        tenant_id=admin.tenant_id,
        data={"tenant_id": str(tid) if tid else None},
    )
    await session.commit()
    return buf.getvalue()
