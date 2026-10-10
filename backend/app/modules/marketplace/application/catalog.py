"""Browsing the marketplace, and the admin catalogue (types and recommendations)."""

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import ValidationError
from sqlalchemy import ColumnElement, Select, delete, exists, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.marketplace.domain.enums import Category, RecommendationKind
from app.modules.marketplace.infrastructure.models import (
    CartItem,
    OrderItem,
    Recommendation,
    RecommendationType,
)
from app.modules.marketplace.schemas.catalog import (
    CardPage,
    PremiumContent,
    RecommendationAdmin,
    RecommendationAdminPage,
    RecommendationCard,
    RecommendationCreate,
    RecommendationDetail,
    RecommendationUpdate,
    TypeCreate,
    TypeOut,
    TypeUpdate,
    _Pricing,
)
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.tenancy.scope import admin_tenant, check_tenant
from app.shared.errors import AppError, Conflict, NotFound
from app.shared.patching import patch

Sort = Literal["newest", "price_asc", "price_desc", "expiring"]
ORDER: dict[str, tuple[Any, ...]] = {
    "newest": (Recommendation.published_on.desc(), Recommendation.created_at.desc()),
    "price_asc": (Recommendation.price.asc(), Recommendation.title),
    "price_desc": (Recommendation.price.desc(), Recommendation.title),
    "expiring": (Recommendation.expires_on.asc(), Recommendation.title),
}


def today() -> date:
    return date.today()


def live(on: date) -> list[ColumnElement[bool]]:
    """On sale: active, its shelf active, published and not yet expired."""
    return [
        Recommendation.is_active.is_(True),
        RecommendationType.is_active.is_(True),
        Recommendation.published_on <= on,
        Recommendation.expires_on >= on,
    ]


def owns(user_id: uuid.UUID) -> ColumnElement[bool]:
    return exists().where(OrderItem.user_id == user_id, OrderItem.recommendation_id == Recommendation.id)


# ---- Browsing -------------------------------------------------------------------------------


def _cards(user: CurrentUser) -> Select[Recommendation, str, str, bool, bool]:
    in_cart = exists().where(CartItem.user_id == user.id, CartItem.recommendation_id == Recommendation.id)
    return (
        select(
            Recommendation,
            RecommendationType.name,
            RecommendationType.kind,
            owns(user.id).label("purchased"),
            in_cart.label("in_cart"),
        )
        .join(RecommendationType, RecommendationType.id == Recommendation.type_id)
        .where(Recommendation.tenant_id == user.tenant_id)
    )


def _card_fields(
    rec: Recommendation, type_name: str, kind: str, purchased: bool, in_cart: bool
) -> dict[str, Any]:
    return dict(
        id=rec.id,
        type_id=rec.type_id,
        type_name=type_name,
        kind=kind,
        title=rec.title,
        summary=rec.summary,
        category=rec.category,
        suggested_amount=rec.suggested_amount,
        tenure=rec.tenure,
        expected_return=rec.expected_return,
        list_price=rec.list_price,
        price=rec.price,
        published_on=rec.published_on,
        expires_on=rec.expires_on,
        purchased=purchased,
        in_cart=in_cart,
    )


async def list_types(session: AsyncSession, user: CurrentUser) -> list[TypeOut]:
    rows = await session.scalars(
        select(RecommendationType)
        .where(RecommendationType.tenant_id == user.tenant_id, RecommendationType.is_active.is_(True))
        .order_by(RecommendationType.name)
    )
    return [TypeOut.model_validate(t) for t in rows]


async def browse(
    session: AsyncSession,
    user: CurrentUser,
    *,
    type_id: uuid.UUID | None,
    kind: RecommendationKind | None,
    category: Category | None,
    q: str | None,
    sort: Sort,
    limit: int,
    offset: int,
) -> CardPage:
    stmt = _cards(user).where(*live(today()))
    if type_id:
        stmt = stmt.where(Recommendation.type_id == type_id)
    if kind:
        stmt = stmt.where(RecommendationType.kind == kind)
    if category:
        stmt = stmt.where(Recommendation.category == category)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(func.lower(Recommendation.title).like(like), func.lower(Recommendation.summary).like(like))
        )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(stmt.order_by(*ORDER[sort], Recommendation.id).limit(limit).offset(offset))
    return CardPage(
        items=[
            RecommendationCard(**_card_fields(rec, name, k, owned, cart))
            for rec, name, k, owned, cart in rows
        ],
        total=total,
    )


async def detail(session: AsyncSession, user: CurrentUser, rec_id: uuid.UUID) -> RecommendationDetail:
    row = (await session.execute(_cards(user).where(Recommendation.id == rec_id))).one_or_none()
    if row is None:
        raise NotFound("Recommendation not found")
    rec, type_name, kind, purchased, in_cart = row
    on = today()
    shelf = await session.get_one(RecommendationType, rec.type_id)
    on_sale = rec.is_active and shelf.is_active and rec.published_on <= on <= rec.expires_on
    # Buyers keep access after it stops being sold; nobody else can see it then.
    if not on_sale and not purchased:
        raise NotFound("Recommendation not found")
    premium = (
        PremiumContent(instrument=rec.instrument, research_notes=rec.research_notes, links=list(rec.links))
        if purchased
        else None
    )
    return RecommendationDetail(
        **_card_fields(rec, type_name, kind, purchased, in_cart), expired=rec.expires_on < on, premium=premium
    )


# ---- Admin: shared --------------------------------------------------------------------------


def _audit(
    session: AsyncSession,
    admin: CurrentUser,
    action: str,
    tenant_id: uuid.UUID,
    kind: str,
    row_id: uuid.UUID,
    **data: Any,
) -> None:
    record(
        session,
        action,
        actor_id=admin.id,
        tenant_id=tenant_id,
        entity_type=kind,
        entity_id=row_id,
        data=data or None,
    )


# ---- Admin: types ---------------------------------------------------------------------------


async def admin_types(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None
) -> list[TypeOut]:
    tid = admin_tenant(admin, tenant_id)
    rows = await session.scalars(
        select(RecommendationType)
        .where(RecommendationType.tenant_id == tid)
        .order_by(RecommendationType.name)
    )
    return [TypeOut.model_validate(t) for t in rows]


async def _type(session: AsyncSession, admin: CurrentUser, type_id: uuid.UUID) -> RecommendationType:
    row = await session.get(RecommendationType, type_id)
    if row is None:
        raise NotFound("Recommendation type not found")
    check_tenant(admin, row.tenant_id, "Recommendation type")
    return row


async def _unique_type_name(
    session: AsyncSession, tenant_id: uuid.UUID, name: str, own: uuid.UUID | None
) -> None:
    clash = await session.scalar(
        select(RecommendationType.id).where(
            RecommendationType.tenant_id == tenant_id,
            func.lower(RecommendationType.name) == name.lower(),
            RecommendationType.id != own if own else true(),
        )
    )
    if clash:
        raise Conflict("A recommendation type with that name already exists")


async def create_type(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None, body: TypeCreate
) -> TypeOut:
    tid = admin_tenant(admin, tenant_id)
    await _unique_type_name(session, tid, body.name, None)
    row = RecommendationType(id=uuid.uuid4(), tenant_id=tid, **body.model_dump())
    session.add(row)
    _audit(session, admin, "catalog.type_created", tid, "recommendation_type", row.id)
    await session.commit()
    return TypeOut.model_validate(row)


async def update_type(
    session: AsyncSession, admin: CurrentUser, type_id: uuid.UUID, body: TypeUpdate
) -> TypeOut:
    row = await _type(session, admin, type_id)
    if body.name is not None:
        await _unique_type_name(session, row.tenant_id, body.name, row.id)
    fields = patch(row, body, nullable={"description"})
    _audit(
        session, admin, "catalog.type_updated", row.tenant_id, "recommendation_type", row.id, fields=fields
    )
    await session.commit()
    await session.refresh(row)
    return TypeOut.model_validate(row)


async def delete_type(session: AsyncSession, admin: CurrentUser, type_id: uuid.UUID) -> None:
    row = await _type(session, admin, type_id)
    if await session.scalar(select(exists().where(Recommendation.type_id == row.id))):
        raise Conflict("Move or delete this type's recommendations first, or switch the type off instead")
    await session.delete(row)
    _audit(session, admin, "catalog.type_deleted", row.tenant_id, "recommendation_type", row.id)
    await session.commit()


# ---- Admin: recommendations -----------------------------------------------------------------


async def admin_recommendations(
    session: AsyncSession,
    admin: CurrentUser,
    tenant_id: uuid.UUID | None,
    type_id: uuid.UUID | None,
    q: str | None,
    limit: int,
    offset: int,
) -> RecommendationAdminPage:
    stmt = select(Recommendation).where(Recommendation.tenant_id == admin_tenant(admin, tenant_id))
    if type_id:
        stmt = stmt.where(Recommendation.type_id == type_id)
    if q:
        stmt = stmt.where(func.lower(Recommendation.title).like(f"%{q.lower()}%"))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(
        stmt.order_by(Recommendation.published_on.desc(), Recommendation.title).limit(limit).offset(offset)
    )
    return RecommendationAdminPage(items=[RecommendationAdmin.model_validate(r) for r in rows], total=total)


async def admin_recommendation(
    session: AsyncSession, admin: CurrentUser, rec_id: uuid.UUID
) -> Recommendation:
    row = await session.get(Recommendation, rec_id)
    if row is None:
        raise NotFound("Recommendation not found")
    check_tenant(admin, row.tenant_id, "Recommendation")
    return row


async def _type_in(session: AsyncSession, tenant_id: uuid.UUID, type_id: uuid.UUID) -> None:
    if not await session.scalar(
        select(exists().where(RecommendationType.id == type_id, RecommendationType.tenant_id == tenant_id))
    ):
        raise AppError("Choose a recommendation type from this marketplace", code="invalid_type")


async def create_recommendation(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None, body: RecommendationCreate
) -> RecommendationAdmin:
    tid = admin_tenant(admin, tenant_id)
    await _type_in(session, tid, body.type_id)
    row = Recommendation(id=uuid.uuid4(), tenant_id=tid, **body.model_dump())
    session.add(row)
    _audit(session, admin, "catalog.recommendation_created", tid, "recommendation", row.id)
    await session.commit()
    await session.refresh(row)
    return RecommendationAdmin.model_validate(row)


async def update_recommendation(
    session: AsyncSession, admin: CurrentUser, rec_id: uuid.UUID, body: RecommendationUpdate
) -> RecommendationAdmin:
    row = await admin_recommendation(session, admin, rec_id)
    if body.type_id is not None:
        await _type_in(session, row.tenant_id, body.type_id)
    # Check the merged figures before touching the row, so a refused edit leaves nothing dirty.
    changes = body.model_dump(exclude_unset=True)
    merged = {k: getattr(row, k) if changes.get(k) is None else changes[k] for k in _Pricing.model_fields}
    try:
        _Pricing(**merged)
    except ValidationError as e:
        raise AppError(e.errors()[0]["msg"].removeprefix("Value error, "), code="invalid_value") from e
    fields = patch(row, body, nullable=set())
    _audit(
        session,
        admin,
        "catalog.recommendation_updated",
        row.tenant_id,
        "recommendation",
        row.id,
        fields=fields,
    )
    await session.commit()
    await session.refresh(row)
    return RecommendationAdmin.model_validate(row)


async def delete_recommendation(session: AsyncSession, admin: CurrentUser, rec_id: uuid.UUID) -> None:
    row = await admin_recommendation(session, admin, rec_id)
    if await session.scalar(select(exists().where(OrderItem.recommendation_id == row.id))):
        raise Conflict(
            "People have bought this recommendation, so it can't be deleted. Switch it off instead."
        )
    await session.execute(delete(CartItem).where(CartItem.recommendation_id == row.id))
    await session.delete(row)
    _audit(session, admin, "catalog.recommendation_deleted", row.tenant_id, "recommendation", row.id)
    await session.commit()
