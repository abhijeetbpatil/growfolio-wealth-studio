from unittest.mock import MagicMock

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Tenant
from tests.helpers import PASSWORD, auth, login

TOKEN = "/api/v1/auth/token"


async def test_register_login_me(client: AsyncClient, tenant: Tenant) -> None:
    r = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "New@Example.com",
            "password": PASSWORD,
            "first_name": " Ada ",
            "last_name": "Lovelace",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == "new@example.com"
    assert body["first_name"] == "Ada"
    assert body["role"] == "user"
    assert body["tenant_id"] == str(tenant.id)
    assert "password_hash" not in body

    token = await login(client, "NEW@example.com")
    me = await client.get("/api/v1/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.json()["permissions"] == ["ai.use"]  # members may use AI, paid from their wallet


async def test_register_duplicate_email(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("dup@example.com")
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": PASSWORD, "first_name": "A", "last_name": "B"},
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


async def test_register_validates_password_length(client: AsyncClient, tenant: Tenant) -> None:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "password": "short", "first_name": "A", "last_name": "B"},
    )
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    assert err["request_id"] == r.headers["x-request-id"]


async def test_login_wrong_password_is_generic_and_audited(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    await make_user("u@example.com")
    for email in ("u@example.com", "nobody@example.com"):
        r = await client.post(
            TOKEN, data={"grant_type": "password", "username": email, "password": "wrong-pass-123"}
        )
        assert r.status_code == 401
        assert r.json()["error"] == {
            **r.json()["error"],
            "code": "invalid_grant",
            "message": "Incorrect email or password",
        }
    failures = (await session.scalars(select(AuditLog).where(AuditLog.action == "auth.login_failed"))).all()
    assert len(failures) == 2


async def test_inactive_user_cannot_login(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    user = await make_user("off@example.com")
    user.is_active = False
    r = await client.post(
        TOKEN, data={"grant_type": "password", "username": "off@example.com", "password": PASSWORD}
    )
    assert r.status_code == 401


async def test_login_rate_limited(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("rl@example.com")
    data = {"grant_type": "password", "username": "rl@example.com", "password": "wrong-pass-123"}
    codes = [(await client.post(TOKEN, data=data)).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


async def test_refresh_rotates_and_reuse_revokes_family(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("r@example.com")
    await login(client, "r@example.com")
    first = client.cookies["gf_refresh"]

    r = await client.post(TOKEN, data={"grant_type": "refresh_token"})
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"] == "no-store"
    second = client.cookies["gf_refresh"]
    assert second != first

    # Replaying the rotated token is treated as theft: it fails and kills the live token too.
    client.cookies.set("gf_refresh", first, path="/api/v1/auth")
    assert (await client.post(TOKEN, data={"grant_type": "refresh_token"})).status_code == 401
    client.cookies.set("gf_refresh", second, path="/api/v1/auth")
    assert (await client.post(TOKEN, data={"grant_type": "refresh_token"})).status_code == 401


async def test_refresh_without_cookie(client: AsyncClient) -> None:
    r = await client.post(TOKEN, data={"grant_type": "refresh_token"})
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Bearer")


async def test_logout_revokes_refresh(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("lo@example.com")
    await login(client, "lo@example.com")
    raw = client.cookies["gf_refresh"]
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    client.cookies.set("gf_refresh", raw, path="/api/v1/auth")
    assert (await client.post(TOKEN, data={"grant_type": "refresh_token"})).status_code == 401


async def test_me_requires_valid_token(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=auth("not-a-jwt"))).status_code == 401


async def test_password_reset_flow(client: AsyncClient, make_user, outbox: MagicMock) -> None:  # type: ignore[no-untyped-def]
    await make_user("reset@example.com")
    r = await client.post("/api/v1/auth/password/forgot", json={"email": "reset@example.com"})
    assert r.status_code == 202
    to, _subject, body = outbox.call_args.args
    assert to == "reset@example.com"
    token = body.split("token=")[1].split()[0]

    new = "a-brand-new-password"
    assert (
        await client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new})
    ).status_code == 204
    # single use
    assert (
        await client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new})
    ).status_code == 401
    await login(client, "reset@example.com", new)


async def test_forgot_password_unknown_email_looks_identical(
    client: AsyncClient, tenant: Tenant, outbox: MagicMock
) -> None:
    r = await client.post("/api/v1/auth/password/forgot", json={"email": "ghost@example.com"})
    assert r.status_code == 202
    outbox.assert_not_called()


async def test_change_password_revokes_sessions(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("cp@example.com")
    token = await login(client, "cp@example.com")
    bad = await client.post(
        "/api/v1/auth/password/change",
        headers=auth(token),
        json={"current_password": "nope", "new_password": "another-password-1"},
    )
    assert bad.status_code == 401
    ok = await client.post(
        "/api/v1/auth/password/change",
        headers=auth(token),
        json={"current_password": PASSWORD, "new_password": "another-password-1"},
    )
    assert ok.status_code == 204
    assert (await client.post(TOKEN, data={"grant_type": "refresh_token"})).status_code == 401


async def test_security_headers_and_request_id(client: AsyncClient) -> None:
    r = await client.get("/healthz", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
    assert r.headers["x-content-type-options"] == "nosniff"
    r = await client.get("/healthz", headers={"X-Request-ID": "bad id\n"})
    assert r.headers["x-request-id"] != "bad id\n"
