"""Authentication and user schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import UserRole
from app.schemas.common import EnumStr, ORMModel


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class UserCreateRequest(BaseModel):
    """Payload for provisioning a new (demo) user account.

    ``email`` uses a light shape check (rather than a strict deliverability check) so it
    stays consistent with the seeded demo accounts, which deliberately use the reserved
    ``example.invalid`` domain.
    """

    username: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    role: UserRole = UserRole.ANALYST
    password: str = Field(min_length=8, max_length=200)


class UserOut(ORMModel):
    id: int
    username: str
    full_name: str
    email: str | None = None
    role: EnumStr
    is_active: bool
    last_login_at: datetime | None = None


class UserListItem(UserOut):
    """A user-directory row (admin user management)."""

    created_at: datetime


class RoleUpdateRequest(BaseModel):
    role: UserRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access-token lifetime in seconds.")
    user: UserOut
