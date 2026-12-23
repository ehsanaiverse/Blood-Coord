# Pydantic schemas for Requester

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.validation import (
    GMAIL_PATTERN,
    normalize_gmail,
    validate_password_strength,
)

EMAIL_PATTERN = GMAIL_PATTERN


class RequesterSignup(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str
    address: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., max_length=72)
    confirm_password: str = Field(..., max_length=72)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_gmail(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def passwords_match(self) -> "RequesterSignup":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match")
        return self


class RequesterLogin(BaseModel):
    email: str
    password: str = Field(..., min_length=1)


class RequesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    public_id: UUID | str
    name: str
    address: str
    email_verified: bool


class RequesterMeOut(RequesterOut):
    """Own profile response — includes email."""

    email: str


class RequesterSignupResponse(BaseModel):
    requester: RequesterOut
    message: str
