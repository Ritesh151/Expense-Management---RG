from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.security import UserRole


class StrictModel(BaseModel):
    """Base schema rejecting unexpected fields such as client-supplied roles."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterRequest(StrictModel):
    full_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=128)
    confirm_password: str = Field(..., min_length=10, max_length=128)
    terms_accepted: bool

    @model_validator(mode="after")
    def validate_passwords_and_terms(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if not self.terms_accepted:
            raise ValueError("Terms must be accepted")
        return self


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class VerifyEmailRequest(StrictModel):
    token: str = Field(..., min_length=16, max_length=256)


class ResendVerificationRequest(StrictModel):
    email: EmailStr


class ForgotPasswordRequest(StrictModel):
    email: EmailStr


class ResetPasswordRequest(StrictModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=128)
    confirm_password: str = Field(..., min_length=10, max_length=128)

    @model_validator(mode="after")
    def validate_passwords_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)
    confirm_password: str = Field(..., min_length=10, max_length=128)

    @model_validator(mode="after")
    def validate_passwords(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if self.current_password == self.new_password:
            raise ValueError("New password must differ from current password")
        return self


SupportedLocale = Literal["en", "gu"]


class UpdateProfileRequest(StrictModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    preferred_locale: SupportedLocale | None = None


class UpdatePreferencesRequest(StrictModel):
    preferred_locale: SupportedLocale


class UserPublic(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    role: UserRole
    email_verified: bool
    preferred_locale: SupportedLocale = "en"
    created_at: datetime


class SessionPublic(BaseModel):
    id: str
    user_agent: str | None
    ip_address: str | None
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime
    is_current: bool
