import uuid
from dataclasses import asdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.profile.application.service import get_profile
from app.modules.wealth.application.common import audit, ensure_room, owned, today
from app.modules.wealth.domain import insurance
from app.modules.wealth.domain.enums import PolicyType
from app.modules.wealth.infrastructure.models import InsurancePolicy
from app.modules.wealth.schemas.insurance import CoverOut, InsuranceOut, PolicyCreate, PolicyOut, PolicyUpdate
from app.platform.deps import CurrentUser
from app.shared.errors import AppError
from app.shared.patching import patch

MAX_POLICIES = 100


def _policy_out(p: InsurancePolicy) -> PolicyOut:
    now = today()
    return PolicyOut(
        id=p.id,
        policy_type=PolicyType(p.policy_type),
        insurer=p.insurer,
        plan_name=p.plan_name,
        policy_number=p.policy_number,
        sum_insured=p.sum_insured,
        annual_premium=p.annual_premium,
        start_date=p.start_date,
        end_date=p.end_date,
        members_covered=p.members_covered,
        notes=p.notes,
        updated_at=p.updated_at,
        renewal_status=insurance.renewal_status(p.start_date, p.end_date, now),
        days_to_renewal=(p.end_date - now).days if p.end_date and p.end_date >= now else None,
    )


async def get_insurance(session: AsyncSession, user: CurrentUser) -> InsuranceOut:
    policies = list(
        await session.scalars(
            select(InsurancePolicy)
            .where(InsurancePolicy.user_id == user.id)
            .order_by(InsurancePolicy.end_date.asc().nulls_last(), InsurancePolicy.insurer)
        )
    )
    profile = await get_profile(session, user.id)
    now = today()
    cover = insurance.cover(policies, now, profile.monthly_income, profile.dependents, profile.city)
    return InsuranceOut(
        annual_premium=sum((p.annual_premium for p in policies if insurance.is_in_force(p, now)), Decimal(0)),
        cover=[CoverOut(**asdict(c)) for c in cover],
        policies=[_policy_out(p) for p in policies],
    )


async def create_policy(session: AsyncSession, user: CurrentUser, body: PolicyCreate) -> PolicyOut:
    await ensure_room(session, InsurancePolicy, user, MAX_POLICIES, "policies")
    p = InsurancePolicy(user_id=user.id, tenant_id=user.tenant_id, **body.model_dump())
    session.add(p)
    await session.flush()
    audit(session, user, "insurance_policy.created", "insurance_policy", p.id, policy_type=p.policy_type)
    await session.commit()
    await session.refresh(p)
    return _policy_out(p)


async def update_policy(
    session: AsyncSession, user: CurrentUser, policy_id: uuid.UUID, body: PolicyUpdate
) -> PolicyOut:
    p = await owned(session, InsurancePolicy, user, policy_id, "Policy")
    start = body.start_date or p.start_date
    end = body.end_date if "end_date" in body.model_fields_set else p.end_date
    if end is not None and end <= start:
        raise AppError("End date must be after the start date", code="invalid_dates")
    fields = patch(p, body, nullable={"plan_name", "policy_number", "end_date", "members_covered", "notes"})
    audit(session, user, "insurance_policy.updated", "insurance_policy", p.id, fields=fields)
    await session.commit()
    await session.refresh(p)
    return _policy_out(p)


async def delete_policy(session: AsyncSession, user: CurrentUser, policy_id: uuid.UUID) -> None:
    p = await owned(session, InsurancePolicy, user, policy_id, "Policy")
    audit(session, user, "insurance_policy.deleted", "insurance_policy", p.id, policy_type=p.policy_type)
    await session.delete(p)
    await session.commit()
