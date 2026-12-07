"""Authentication, user profile, TOTP, passkey, and session schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

ValidEmail = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=5,
        max_length=255,
        pattern=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",
    ),
]


class RegisterRequest(BaseModel):
    email: ValidEmail
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=16)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class PasswordResetRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)


class TotpVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=16)


class PasskeyRegisterOptionsRequest(BaseModel):
    name: str = Field(default="My Passkey", min_length=1, max_length=120)


class PasskeyRegisterVerifyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    challenge: str = Field(min_length=10, max_length=256)
    credential: dict[str, Any]


class PasskeyLoginOptionsRequest(BaseModel):
    identifier: str | None = Field(default=None, max_length=255)


class PasskeyLoginVerifyRequest(BaseModel):
    challenge: str = Field(min_length=10, max_length=256)
    credential: dict[str, Any]


class PasskeyRenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    full_name: str
    is_active: bool
    totp_enabled: bool
    roles: list[str]
    permissions: list[str]
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserOut
    csrf_token: str
    requires_totp: bool = False


class PasskeyOut(BaseModel):
    id: str
    name: str
    transports: list[str]
    aaguid: str
    sign_count: int
    last_used_at: datetime | None
    created_at: datetime
    revoked_at: datetime | None


class SessionOut(BaseModel):
    id: str
    ip_address: str
    user_agent: str
    created_at: datetime
    expires_at: datetime
    is_current: bool = False


class LoginAttemptOut(BaseModel):
    id: str
    identifier: str
    auth_method: str
    success: bool
    failure_reason: str
    ip_address: str
    created_at: datetime
