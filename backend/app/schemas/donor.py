# Pydantic schemas for Donor

from datetime import date, datetime
from typing import Optional

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.validation import (
    GMAIL_PATTERN,
    normalize_gmail,
    validate_password_strength,
)
from app.schemas.enums import BloodGroup

EMAIL_PATTERN = GMAIL_PATTERN


class DonorSignup(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., ge=18, le=65)
    gender: str = Field(..., min_length=1, max_length=20)
    blood_group: BloodGroup
    email: str
    address: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., max_length=72)
    confirm_password: str = Field(..., max_length=72)
    weight: Optional[float] = Field(None, ge=30.0, le=300.0)
    health_status: Optional[str] = Field(None, max_length=255)
    last_donation_date: Optional[date] = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_gmail(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def passwords_match(self) -> "DonorSignup":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match")
        return self


class DonorLogin(BaseModel):
    email: str
    password: str = Field(..., min_length=1)


class DonorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    public_id: UUID | str
    name: str
    age: int
    gender: str
    blood_group: BloodGroup
    address: str
    weight: Optional[float] = None
    health_status: Optional[str] = None
    last_donation_date: Optional[date] = None
    eligible_status: bool
    available_to_donate: bool
    email_verified: bool


class DonorMeOut(DonorOut):
    """Own profile response — includes email, unlike public DonorOut."""

    email: str


class DonationHistoryItem(BaseModel):
    id: str
    date: datetime
    hospital: str
    units: int
    blood_type: str
    recipient: str
    status: str


class SignupResponse(BaseModel):
    donor: DonorOut
    message: str
