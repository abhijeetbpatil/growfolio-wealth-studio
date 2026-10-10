import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.core.db import DbSession
from app.modules.marketplace.application import catalog, coupons, orders, sales
from app.modules.marketplace.domain.enums import Category, RecommendationKind
from app.modules.marketplace.schemas.catalog import (
    CardPage,
    RecommendationAdmin,
    RecommendationAdminPage,
    RecommendationCreate,
    RecommendationDetail,
    RecommendationUpdate,
    TypeCreate,
    TypeOut,
    TypeUpdate,
)
from app.modules.marketplace.schemas.coupons import CouponCreate, CouponOut, CouponPage, CouponUpdate
from app.modules.marketplace.schemas.orders import CartOut, CheckoutRequest, CouponInput, OrderOut, OrderPage
from app.modules.marketplace.schemas.sales import SalePage, SalesReport
from app.platform.deps import Authenticated, CurrentUser, client_ip, require
from app.platform.rbac import Permission

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str | None, Query(max_length=100)]
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=64)]

# ---- Shoppers -------------------------------------------------------------------------------

router = APIRouter(prefix="/marketplace", tags=["marketplace"])


@router.get("/types", response_model=list[TypeOut])
async def list_types(user: Authenticated, session: DbSession) -> list[TypeOut]:
    return await catalog.list_types(session, user)


@router.get("/recommendations", response_model=CardPage)
async def browse(
    user: Authenticated,
    session: DbSession,
    type_id: uuid.UUID | None = None,
    kind: RecommendationKind | None = None,
    category: Category | None = None,
    q: Search = None,
    sort: catalog.Sort = "newest",
    limit: Limit = 24,
    offset: Offset = 0,
) -> CardPage:
    return await catalog.browse(
        session,
        user,
        type_id=type_id,
        kind=kind,
        category=category,
        q=q,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get("/recommendations/{rec_id}", response_model=RecommendationDetail)
async def recommendation(rec_id: uuid.UUID, user: Authenticated, session: DbSession) -> RecommendationDetail:
    return await catalog.detail(session, user, rec_id)


@router.get("/cart", response_model=CartOut)
async def cart(
    user: Authenticated, session: DbSession, coupon: Annotated[CouponInput | None, Query()] = None
) -> CartOut:
    return await orders.get_cart(session, user, coupon)


@router.put("/cart/{rec_id}", status_code=204)
async def add_to_cart(rec_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await orders.add_to_cart(session, user, rec_id)
    return Response(status_code=204)


@router.delete("/cart/{rec_id}", status_code=204)
async def remove_from_cart(rec_id: uuid.UUID, user: Authenticated, session: DbSession) -> Response:
    await orders.remove_from_cart(session, user, rec_id)
    return Response(status_code=204)


@router.delete("/cart", status_code=204)
async def clear_cart(user: Authenticated, session: DbSession) -> Response:
    await orders.clear_cart(session, user)
    return Response(status_code=204)


@router.post("/checkout", response_model=OrderOut, status_code=201)
async def checkout(
    body: CheckoutRequest,
    request: Request,
    user: Authenticated,
    session: DbSession,
    idempotency_key: IdempotencyKey,
) -> OrderOut:
    return await orders.checkout(session, user, body, idempotency_key, client_ip(request))


@router.get("/purchases", response_model=OrderPage)
async def purchases(
    user: Authenticated, session: DbSession, limit: Limit = 25, offset: Offset = 0
) -> OrderPage:
    return await orders.purchases(session, user, limit, offset)


# ---- Catalogue admin ------------------------------------------------------------------------

admin_router = APIRouter(prefix="/admin/marketplace", tags=["admin"])
CatalogAdmin = Annotated[CurrentUser, Depends(require(Permission.CATALOG_MANAGE))]


@admin_router.get("/types", response_model=list[TypeOut])
async def admin_types(
    session: DbSession, admin: CatalogAdmin, tenant_id: uuid.UUID | None = None
) -> list[TypeOut]:
    return await catalog.admin_types(session, admin, tenant_id)


@admin_router.post("/types", response_model=TypeOut, status_code=201)
async def create_type(
    body: TypeCreate, session: DbSession, admin: CatalogAdmin, tenant_id: uuid.UUID | None = None
) -> TypeOut:
    return await catalog.create_type(session, admin, tenant_id, body)


@admin_router.patch("/types/{type_id}", response_model=TypeOut)
async def update_type(
    type_id: uuid.UUID, body: TypeUpdate, session: DbSession, admin: CatalogAdmin
) -> TypeOut:
    return await catalog.update_type(session, admin, type_id, body)


@admin_router.delete("/types/{type_id}", status_code=204)
async def delete_type(type_id: uuid.UUID, session: DbSession, admin: CatalogAdmin) -> Response:
    await catalog.delete_type(session, admin, type_id)
    return Response(status_code=204)


@admin_router.get("/recommendations", response_model=RecommendationAdminPage)
async def admin_recommendations(
    session: DbSession,
    admin: CatalogAdmin,
    tenant_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    q: Search = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> RecommendationAdminPage:
    return await catalog.admin_recommendations(session, admin, tenant_id, type_id, q, limit, offset)


@admin_router.get("/recommendations/{rec_id}", response_model=RecommendationAdmin)
async def admin_recommendation(
    rec_id: uuid.UUID, session: DbSession, admin: CatalogAdmin
) -> RecommendationAdmin:
    return RecommendationAdmin.model_validate(await catalog.admin_recommendation(session, admin, rec_id))


@admin_router.post("/recommendations", response_model=RecommendationAdmin, status_code=201)
async def create_recommendation(
    body: RecommendationCreate, session: DbSession, admin: CatalogAdmin, tenant_id: uuid.UUID | None = None
) -> RecommendationAdmin:
    return await catalog.create_recommendation(session, admin, tenant_id, body)


@admin_router.patch("/recommendations/{rec_id}", response_model=RecommendationAdmin)
async def update_recommendation(
    rec_id: uuid.UUID, body: RecommendationUpdate, session: DbSession, admin: CatalogAdmin
) -> RecommendationAdmin:
    return await catalog.update_recommendation(session, admin, rec_id, body)


@admin_router.delete("/recommendations/{rec_id}", status_code=204)
async def delete_recommendation(rec_id: uuid.UUID, session: DbSession, admin: CatalogAdmin) -> Response:
    await catalog.delete_recommendation(session, admin, rec_id)
    return Response(status_code=204)


@admin_router.get("/coupons", response_model=CouponPage)
async def list_coupons(
    session: DbSession,
    admin: CatalogAdmin,
    tenant_id: uuid.UUID | None = None,
    q: Search = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> CouponPage:
    return await coupons.list_coupons(session, admin, tenant_id, q, limit, offset)


@admin_router.post("/coupons", response_model=CouponOut, status_code=201)
async def create_coupon(
    body: CouponCreate, session: DbSession, admin: CatalogAdmin, tenant_id: uuid.UUID | None = None
) -> CouponOut:
    return await coupons.create_coupon(session, admin, tenant_id, body)


@admin_router.patch("/coupons/{coupon_id}", response_model=CouponOut)
async def update_coupon(
    coupon_id: uuid.UUID, body: CouponUpdate, session: DbSession, admin: CatalogAdmin
) -> CouponOut:
    return await coupons.update_coupon(session, admin, coupon_id, body)


@admin_router.delete("/coupons/{coupon_id}", status_code=204)
async def delete_coupon(coupon_id: uuid.UUID, session: DbSession, admin: CatalogAdmin) -> Response:
    await coupons.delete_coupon(session, admin, coupon_id)
    return Response(status_code=204)


# ---- Sales ----------------------------------------------------------------------------------

sales_router = APIRouter(prefix="/admin/sales", tags=["admin"])
SalesReader = Annotated[CurrentUser, Depends(require(Permission.SALES_READ))]


@sales_router.get("", response_model=SalesReport)
async def sales_report(
    session: DbSession,
    admin: SalesReader,
    tenant_id: uuid.UUID | None = None,
    start: date | None = None,
    end: date | None = None,
) -> SalesReport:
    return await sales.report(session, admin, tenant_id, start, end)


@sales_router.get("/orders", response_model=SalePage)
async def sales_orders(
    session: DbSession,
    admin: SalesReader,
    tenant_id: uuid.UUID | None = None,
    start: date | None = None,
    end: date | None = None,
    q: Search = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> SalePage:
    return await sales.sales(session, admin, tenant_id, start, end, q, limit, offset)
