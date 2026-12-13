# Pydantic schemas for Donor

from datetime import date
from typing import Optional

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.phone import PHONE_REGEX, normalize_phone
from app.schemas.enums import BloodGroup
from app.schemas.token import Token


class DonorSignup(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., ge=18, le=65)
    gender: str = Field(..., min_length=1, max_length=20)
    blood_group: BloodGroup
    phone_number: str = Field(..., pattern=PHONE_REGEX)
    email: EmailStr
    address: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=72)
    weight: Optional[float] = Field(None, ge=30.0, le=300.0)
    health_status: Optional[str] = Field(None, max_length=255)
    last_donation_date: Optional[date] = None

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class DonorLogin(BaseModel):
    phone_number: str
    password: str = Field(..., min_length=1)

    @field_validator("phone_number")
    @classmethod
    def _normalize_phone(cls, v: str) -> str:
        return normalize_phone(v)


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
    phone_verified: bool
    email_verified: bool = False
    # NOTE: phone_number and email are deliberately excluded from DonorOut —
    # never expose them through general read endpoints.


class SignupResponse(BaseModel):
    donor: DonorOut
    message: str
