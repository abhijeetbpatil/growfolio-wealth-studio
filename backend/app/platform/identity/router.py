from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Form, Request, Response, status

from app.core.config import get_settings
from app.core.db import DbSession
from app.platform.deps import Authenticated, client_ip
from app.platform.identity import service
from app.platform.identity.models import User
from app.platform.identity.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MeOut,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)
from app.platform.rbac import ROLE_PERMISSIONS, Role
from app.shared.errors import AppError
from app.worker.tasks import send_email

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "gf_refresh"
COOKIE_PATH = "/api/v1/auth"


def _client(request: Request) -> service.ClientInfo:
    return service.ClientInfo(ip=client_ip(request), user_agent=request.headers.get("user-agent"))


def _token_response(response: Response, tokens: service.IssuedTokens) -> TokenResponse:
    s = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=s.refresh_token_ttl_days * 86400,
        path=COOKIE_PATH,
        httponly=True,
        secure=s.cookie_secure,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, request: Request, session: DbSession) -> User:
    return await service.register(session, body, _client(request))


@router.post("/token", response_model=TokenResponse)
async def token(
    request: Request,
    response: Response,
    session: DbSession,
    grant_type: Annotated[Literal["password", "refresh_token"], Form()],
    username: Annotated[str | None, Form(max_length=320)] = None,
    password: Annotated[str | None, Form(max_length=128)] = None,
    refresh_cookie: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> TokenResponse:
    """OAuth 2.0 token endpoint (RFC 6749 §4.3 password grant, §6 refresh).
    The refresh token travels only in an httpOnly cookie, never in the body."""
    if grant_type == "password":
        if not username or not password:
            raise AppError("username and password are required", code="invalid_request")
        tokens = await service.login(session, username, password, _client(request))
    else:
        tokens = await service.refresh(session, refresh_cookie, _client(request))
    return _token_response(response, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session: DbSession,
    refresh_cookie: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> None:
    await service.logout(session, refresh_cookie)
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: ForgotPasswordRequest, request: Request, session: DbSession
) -> dict[str, str]:
    raw = await service.forgot_password(session, body.email, _client(request))
    if raw:
        link = f"{get_settings().frontend_url}/reset-password?token={raw}"
        send_email.delay(
            body.email,
            "Reset your Growfolio password",
            f"Use this link to reset your password. It expires soon and works once.\n\n{link}\n\n"
            "If you didn't request this, you can ignore this email.",
        )
    return {"status": "If an account exists for that email, a reset link has been sent."}


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(body: ResetPasswordRequest, request: Request, session: DbSession) -> None:
    await service.reset_password(session, body.token, body.new_password, _client(request))


@router.post("/password/change", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest, request: Request, user: Authenticated, session: DbSession
) -> None:
    await service.change_password(
        session, user.id, body.current_password, body.new_password, _client(request)
    )


@router.get("/me", response_model=MeOut)
async def me(user: Authenticated, session: DbSession) -> MeOut:
    u = await session.get(User, user.id)
    assert u is not None
    return MeOut.model_validate(
        {**UserOut.model_validate(u).model_dump(), "permissions": sorted(ROLE_PERMISSIONS[Role(u.role)])}
    )
