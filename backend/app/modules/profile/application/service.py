import uuid
from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.profile.infrastructure.models import UserProfile
from app.modules.profile.schemas.profile import ProfileFields, ProfileOut, ProfileUpdate
from app.platform.audit.service import record
from app.platform.identity.models import User
from app.shared.errors import AppError, NotFound

_USER_FIELDS = ("first_name", "last_name")


async def _load(session: AsyncSession, user_id: uuid.UUID) -> tuple[User, UserProfile]:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("User not found")
    profile = await session.get(UserProfile, user_id)
    if profile is None:
        # Parallel first requests (dashboard + insights) both land here; let one insert win.
        await session.execute(
            insert(UserProfile).values(user_id=user_id).on_conflict_do_nothing(index_elements=["user_id"])
        )
        profile = await session.get_one(UserProfile, user_id)
    return user, profile


def _out(user: User, profile: UserProfile) -> ProfileOut:
    data = {f: getattr(profile, f) for f in ProfileFields.model_fields}
    return ProfileOut.model_validate(
        {
            **data,
            "user_id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
    )


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> ProfileOut:
    user, profile = await _load(session, user_id)
    await session.commit()
    return _out(user, profile)


async def update_profile(session: AsyncSession, user_id: uuid.UUID, body: ProfileUpdate) -> ProfileOut:
    changes = body.model_dump(exclude_unset=True)
    if any(f in changes and changes[f] is None for f in _USER_FIELDS):
        raise AppError("Name cannot be empty", code="invalid_name")
    if (changes.get("birth_year") or 0) > date.today().year:
        raise AppError("Birth year cannot be in the future", code="invalid_birth_year")

    user, profile = await _load(session, user_id)
    for key, value in changes.items():
        setattr(user if key in _USER_FIELDS else profile, key, value)
    record(
        session,
        "profile.updated",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="user",
        entity_id=user.id,
        data={"fields": sorted(changes)},  # field names only: no PII in the audit trail
    )
    await session.commit()
    return _out(user, profile)
