"""FAQs: the Help page for readers, and admin management."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content.application import help_search
from app.modules.content.infrastructure.models import Faq
from app.modules.content.schemas.content import FaqCreate, FaqOut, FaqPublic, FaqUpdate
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.tenancy.scope import admin_tenant, check_tenant
from app.shared.errors import NotFound
from app.shared.patching import patch

# ponytail: no paging. A help page past this size needs better grouping, not page numbers.
MAX_FAQS = 500
ORDER = (Faq.category.asc().nulls_last(), Faq.position, Faq.question)


async def help_page(session: AsyncSession, user: CurrentUser) -> list[FaqPublic]:
    rows = await session.scalars(
        select(Faq)
        .where(Faq.tenant_id == user.tenant_id, Faq.is_active.is_(True))
        .order_by(*ORDER)
        .limit(MAX_FAQS)
    )
    return [FaqPublic.model_validate(f) for f in rows]


async def admin_list(session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None) -> list[FaqOut]:
    rows = await session.scalars(
        select(Faq).where(Faq.tenant_id == admin_tenant(admin, tenant_id)).order_by(*ORDER).limit(MAX_FAQS)
    )
    return [FaqOut.model_validate(f) for f in rows]


async def _faq(session: AsyncSession, admin: CurrentUser, faq_id: uuid.UUID) -> Faq:
    row = await session.get(Faq, faq_id)
    if row is None:
        raise NotFound("FAQ not found")
    check_tenant(admin, row.tenant_id, "FAQ")
    return row


def _audit(session: AsyncSession, admin: CurrentUser, action: str, row: Faq, **data: Any) -> None:
    record(
        session,
        action,
        actor_id=admin.id,
        tenant_id=row.tenant_id,
        entity_type="faq",
        entity_id=row.id,
        data=data or None,
    )


async def create(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None, body: FaqCreate
) -> FaqOut:
    row = Faq(
        id=uuid.uuid4(), tenant_id=admin_tenant(admin, tenant_id), **body.model_dump(exclude={"resolves"})
    )
    session.add(row)
    resolved = await help_search.resolve(session, row.tenant_id, body.resolves)
    _audit(session, admin, "content.faq_created", row, **({"resolved": resolved} if resolved else {}))
    await session.commit()
    await session.refresh(row)
    return FaqOut.model_validate(row)


async def update(session: AsyncSession, admin: CurrentUser, faq_id: uuid.UUID, body: FaqUpdate) -> FaqOut:
    row = await _faq(session, admin, faq_id)
    fields = patch(row, body, nullable={"category"})
    _audit(session, admin, "content.faq_updated", row, fields=fields)
    await session.commit()
    await session.refresh(row)
    return FaqOut.model_validate(row)


async def delete(session: AsyncSession, admin: CurrentUser, faq_id: uuid.UUID) -> None:
    row = await _faq(session, admin, faq_id)
    await session.delete(row)
    _audit(session, admin, "content.faq_deleted", row, question=row.question)
    await session.commit()
