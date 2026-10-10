"""Custom user store acting as an OAuth 2.0 authorization server (password + refresh_token grants)."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)
from app.platform import rate_limit
from app.platform.audit.service import record
from app.platform.identity.models import PasswordResetToken, RefreshToken, User
from app.platform.identity.schemas import RegisterRequest
from app.platform.tenancy.models import Tenant
from app.shared.errors import Conflict, NotFound, Unauthorized

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    access_token: str
    expires_in: int
    refresh_token: str


@dataclass(frozen=True, slots=True)
class ClientInfo:
    ip: str | None
    user_agent: str | None


def _now() -> datetime:
    return datetime.now(UTC)


async def can_sign_in(session: AsyncSession, user: User) -> bool:
    """Active user in an active tenant. Switching a tenant off locks out all its users."""
    return user.is_active and bool(
        await session.scalar(select(Tenant.is_active).where(Tenant.id == user.tenant_id))
    )


async def default_tenant_id(session: AsyncSession) -> uuid.UUID:
    tid = await session.scalar(select(Tenant.id).where(Tenant.slug == get_settings().default_tenant_slug))
    if tid is None:
        raise NotFound("Default tenant is not configured")
    return tid


async def register(session: AsyncSession, data: RegisterRequest, client: ClientInfo) -> User:
    if await session.scalar(select(User.id).where(User.email == data.email)):
        raise Conflict("An account with this email already exists", code="email_taken")
    user = User(
        tenant_id=await default_tenant_id(session),
        email=data.email,
        password_hash=hash_password(data.password),
        first_name=data.first_name,
        last_name=data.last_name,
    )
    session.add(user)
    await session.flush()
    record(
        session,
        "auth.register",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="user",
        entity_id=user.id,
        ip=client.ip,
    )
    await session.commit()
    return user


async def _issue(session: AsyncSession, user: User, client: ClientInfo, family_id: uuid.UUID) -> IssuedTokens:
    access, ttl = create_access_token(user_id=user.id, tenant_id=user.tenant_id, role=user.role)
    raw, hashed = new_opaque_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=hashed,
            created_at=_now(),
            expires_at=_now() + timedelta(days=get_settings().refresh_token_ttl_days),
            ip=client.ip,
            user_agent=(client.user_agent or "")[:255] or None,
        )
    )
    return IssuedTokens(access_token=access, expires_in=ttl, refresh_token=raw)


async def login(session: AsyncSession, email: str, password: str, client: ClientInfo) -> IssuedTokens:
    s = get_settings()
    email = email.strip().lower()
    limiter_key = f"login:{client.ip}:{email}"
    await rate_limit.hit(limiter_key, limit=s.login_max_attempts, window_seconds=s.login_window_seconds)

    user = await session.scalar(select(User).where(User.email == email))
    # Always run a hash verification so response time doesn't leak whether the email exists.
    ok = verify_password(password, user.password_hash if user else DUMMY_HASH)
    if not user or not ok or not await can_sign_in(session, user):
        record(
            session,
            "auth.login_failed",
            actor_id=user.id if user else None,
            tenant_id=user.tenant_id if user else None,
            data={"email": email},
            ip=client.ip,
        )
        await session.commit()
        raise Unauthorized("Incorrect email or password", code="invalid_grant")

    await rate_limit.reset(limiter_key)
    user.last_login_at = _now()
    tokens = await _issue(session, user, client, family_id=uuid.uuid4())
    record(session, "auth.login", actor_id=user.id, tenant_id=user.tenant_id, ip=client.ip)
    await session.commit()
    return tokens


async def refresh(session: AsyncSession, raw_token: str | None, client: ClientInfo) -> IssuedTokens:
    if not raw_token:
        raise Unauthorized("Missing refresh token", code="invalid_grant")
    token = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)).with_for_update()
    )
    if token is None:
        raise Unauthorized("Invalid refresh token", code="invalid_grant")

    if token.revoked_at is not None:
        # A rotated token was presented again: assume theft, kill the whole session family.
        await _revoke_family(session, token.family_id)
        record(
            session,
            "auth.refresh_reuse_detected",
            actor_id=token.user_id,
            entity_type="token_family",
            entity_id=token.family_id,
            ip=client.ip,
        )
        await session.commit()
        raise Unauthorized("Invalid refresh token", code="invalid_grant")

    user = await session.get(User, token.user_id)
    if token.expires_at <= _now() or user is None or not await can_sign_in(session, user):
        raise Unauthorized("Invalid refresh token", code="invalid_grant")

    token.revoked_at = _now()
    tokens = await _issue(session, user, client, family_id=token.family_id)
    await session.commit()
    return tokens


async def _revoke_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


async def revoke_all_for_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


async def logout(session: AsyncSession, raw_token: str | None) -> None:
    if not raw_token:
        return
    token = await session.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)))
    if token:
        await _revoke_family(session, token.family_id)
        record(session, "auth.logout", actor_id=token.user_id)
        await session.commit()


async def forgot_password(session: AsyncSession, email: str, client: ClientInfo) -> str | None:
    """Creates a reset token if the account exists. Returns the raw token (for the email) or None.
    Callers must respond identically either way so account existence isn't revealed."""
    await rate_limit.hit(f"forgot:{client.ip}", limit=5, window_seconds=900)
    user = await session.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user is None:
        return None
    raw, hashed = new_opaque_token()
    session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hashed,
            expires_at=_now() + timedelta(minutes=get_settings().password_reset_ttl_minutes),
        )
    )
    record(session, "auth.password_reset_requested", actor_id=user.id, tenant_id=user.tenant_id, ip=client.ip)
    await session.commit()
    return raw


async def reset_password(
    session: AsyncSession, raw_token: str, new_password: str, client: ClientInfo
) -> None:
    prt = await session.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if prt is None or prt.used_at is not None or prt.expires_at <= _now():
        raise Unauthorized("Reset link is invalid or has expired", code="invalid_token")
    user = await session.get(User, prt.user_id)
    if user is None:
        raise Unauthorized("Reset link is invalid or has expired", code="invalid_token")
    prt.used_at = _now()
    user.password_hash = hash_password(new_password)
    await revoke_all_for_user(session, user.id)
    record(session, "auth.password_reset", actor_id=user.id, tenant_id=user.tenant_id, ip=client.ip)
    await session.commit()


async def change_password(
    session: AsyncSession, user_id: uuid.UUID, current: str, new: str, client: ClientInfo
) -> None:
    user = await session.get(User, user_id)
    if user is None or not verify_password(current, user.password_hash):
        raise Unauthorized("Current password is incorrect", code="invalid_password")
    user.password_hash = hash_password(new)
    await revoke_all_for_user(session, user.id)
    record(session, "auth.password_changed", actor_id=user.id, tenant_id=user.tenant_id, ip=client.ip)
    await session.commit()
