import uuid
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.platform.rbac import Permission

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=10, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterRequest(BaseModel):
    email: Email
    password: Password
    first_name: Name
    last_name: Name


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  (OAuth token_type, not a secret)
    expires_in: int


class ForgotPasswordRequest(BaseModel):
    email: Email


class ResetPasswordRequest(BaseModel):
    token: Annotated[str, Field(min_length=20, max_length=200)]
    new_password: Password


class ChangePasswordRequest(BaseModel):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: Password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    role: str
    is_active: bool


class MeOut(UserOut):
    permissions: list[Permission]


class PermissionOut(BaseModel):
    key: Permission
    group: str
    label: str
    description: str
    platform_only: bool
    """Held only by the super admin; can't be given to another role."""


RoleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
RoleDescription = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class RoleIn(BaseModel):
    name: RoleName
    description: RoleDescription = ""
    permissions: list[Permission] = Field(default_factory=list, max_length=len(Permission))


class RoleOut(BaseModel):
    key: str
    name: str
    description: str
    is_builtin: bool
    editable: bool
    """False for the super admin, which always holds every permission."""
    permissions: list[Permission]
    user_count: int
    """Users holding the role, within the caller's tenant (every tenant for a super admin)."""
