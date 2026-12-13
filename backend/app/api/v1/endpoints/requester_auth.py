from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.database import get_db
from app.core.phone import normalize_phone, phone_variants
from app.core.security import (
    blacklist_token,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.crud.requester import create_requester, get_requester_by_email, get_requester_by_phone
from app.models.verification_code import VerificationCode
from app.rate_limit import check_rate_limit, reset_rate_limit
from app.schemas.requester import RequesterOut, RequesterSignup, RequesterSignupResponse
from app.schemas.token import Token
from app.services.email import mask_email, send_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/requester-auth", tags=["requester-auth"])


class ForgotPasswordRequest(BaseModel):
    phone_number: str


class VerifyCodeRequest(BaseModel):
    phone_number: str
    code: str


class ResetPasswordRequest(BaseModel):
    phone_number: str
    code: str
    new_password: str


def _store_code(db: Session, phone: str, code: str, purpose: str, role: str = "requester", ttl_minutes: int = 10) -> None:
    db.query(VerificationCode).filter(
        VerificationCode.phone_number == phone,
        VerificationCode.purpose == purpose,
        VerificationCode.role == role,
    ).delete()
    entry = VerificationCode(
        phone_number=phone,
        code=code,
        purpose=purpose,
        role=role,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
    )
    db.add(entry)
    db.commit()


def _verify_code(
    db: Session, phone: str, code: str, purpose: str, role: str = "requester", consume: bool = True
) -> bool:
    entry = (
        db.query(VerificationCode)
        .filter(
            VerificationCode.phone_number == phone,
            VerificationCode.purpose == purpose,
            VerificationCode.role == role,
            VerificationCode.used == False,
        )
        .order_by(VerificationCode.created_at.desc())
        .first()
    )
    if not entry:
        return False
    expires_at = entry.expires_at
    if expires_at.tzinfo is None:
        # SQLite returns naive datetimes; stored values are UTC.
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires_at:
        db.delete(entry)
        db.commit()
        return False
    if not hmac.compare_digest(entry.code, code):
        return False
    if consume:
        entry.used = True
        db.commit()
    return True


def _email_code(to: str, subject: str, body: str) -> None:
    """Send an OTP email; a delivery failure becomes a clear 503, not a 500."""
    try:
        send_email(to, subject, body)
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="We could not send the verification email. Please try again shortly.",
        )


def _limit_code_attempts(phone: str) -> None:
    """Per-phone cap on guesses so a 6-digit code cannot be brute-forced."""
    check_rate_limit(f"otp:requester:{phone}")


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        domain=settings.COOKIE_DOMAIN,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        domain=settings.COOKIE_DOMAIN,
        path="/api/v1/requester-auth/refresh",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("access_token", domain=settings.COOKIE_DOMAIN)
    response.delete_cookie("refresh_token", domain=settings.COOKIE_DOMAIN, path="/api/v1/requester-auth/refresh")


@router.post("/signup", response_model=RequesterSignupResponse, status_code=status.HTTP_201_CREATED)
def signup_requester(request: Request, requester_in: RequesterSignup, db: Session = Depends(get_db)):
    logger.info("[REQUESTER SIGNUP] Phone: %s, Name: %s", requester_in.phone_number, requester_in.name)
    # Rate limit by both IP and phone to prevent abuse
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)
    check_rate_limit(f"signup:{requester_in.phone_number}")
    if get_requester_by_phone(db, requester_in.phone_number):
        logger.info("[REQUESTER SIGNUP] Phone already exists: %s", requester_in.phone_number)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A requester with this phone number already exists.",
        )
    if get_requester_by_email(db, requester_in.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A requester with this email already exists.",
        )
    requester = create_requester(db, requester_in)

    phone = normalize_phone(requester_in.phone_number)
    code = f"{secrets.randbelow(1_000_000):06d}"
    _store_code(db, phone, code, "signup", role="requester")
    try:
        _email_code(
            requester.email,
            "Your Blood-Coord verification code",
            f"Your Blood-Coord verification code is {code}. It expires in 10 minutes.",
        )
    except HTTPException:
        # Don't leave an unverifiable account behind: the user must be able to retry signup.
        db.query(VerificationCode).filter(
            VerificationCode.phone_number == phone, VerificationCode.role == "requester"
        ).delete()
        db.delete(requester)
        db.commit()
        raise
    logger.info("[REQUESTER SIGNUP] Verification code generated for %s", phone)

    return {
        "requester": requester,
        "message": "Signup successful. A verification code was sent to your email ({mask}).".format(mask=mask_email(requester.email)),
    }


@router.post("/login")
def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    requester = None
    for candidate in phone_variants(form_data.username):
        requester = get_requester_by_phone(db, candidate)
        if requester:
            break
    if requester is None:
        requester = get_requester_by_phone(db, normalize_phone(form_data.username))
    if not requester or not verify_password(form_data.password, requester.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect phone number or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not requester.phone_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please verify your email to sign in.",
        )
    reset_rate_limit(client_ip)

    token_data = {"sub": str(requester.public_id), "role": "requester"}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    _set_auth_cookies(response, access_token, refresh_token)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/refresh")
def refresh_token(request: Request, response: Response, db: Session = Depends(get_db)):
    refresh = request.cookies.get("refresh_token")
    if not refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found",
        )

    payload = decode_refresh_token(refresh)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    from app.crud.requester import get_requester_by_public_id
    requester = get_requester_by_public_id(db, payload.get("sub"))
    if not requester:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Requester not found")

    blacklist_token(refresh)

    token_data = {"sub": str(requester.public_id), "role": "requester"}
    new_access = create_access_token(data=token_data)
    new_refresh = create_refresh_token(data=token_data)

    _set_auth_cookies(response, new_access, new_refresh)
    return {"access_token": new_access, "token_type": "bearer"}


@router.post("/logout")
def logout(request: Request, response: Response):
    refresh = request.cookies.get("refresh_token")
    if refresh:
        blacklist_token(refresh)
    _clear_auth_cookies(response)
    return {"message": "Logged out"}


@router.post("/forgot-password")
def forgot_password(req: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    phone = normalize_phone(req.phone_number)
    requester = None
    for candidate in phone_variants(req.phone_number):
        requester = get_requester_by_phone(db, candidate)
        if requester:
            break
    if requester is None:
        requester = get_requester_by_phone(db, phone)

    if not requester:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this phone number.",
        )

    if not requester.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No email is on file for this account. Please contact support.",
        )
    code = f"{secrets.randbelow(900000) + 100000}"
    _store_code(db, phone, code, "reset", role="requester")
    _email_code(
        requester.email,
        "Your Blood-Coord password reset code",
        f"Your Blood-Coord password reset code is {code}. It expires in 10 minutes.",
    )
    logger.info("[REQUESTER RESET] Code generated for %s", phone)
    return {"message": f"Reset code sent to your email ({mask_email(requester.email)})."}


@router.post("/verify-reset-code")
def verify_reset_code(req: VerifyCodeRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    phone = normalize_phone(req.phone_number)
    _limit_code_attempts(phone)
    if not _verify_code(db, phone, req.code, "reset", role="requester", consume=False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired code.",
        )
    return {"message": "Code verified. You may now reset your password."}


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    pw = req.new_password
    if len(pw) < 8 or not any(c.isupper() for c in pw) or not any(c.islower() for c in pw) or not any(c.isdigit() for c in pw):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters with 1 uppercase, 1 lowercase, and 1 digit.",
        )

    phone = normalize_phone(req.phone_number)
    _limit_code_attempts(phone)
    if not _verify_code(db, phone, req.code, "reset", role="requester"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired code.",
        )

    requester = None
    for candidate in phone_variants(req.phone_number):
        requester = get_requester_by_phone(db, candidate)
        if requester:
            break
    if requester is None:
        requester = get_requester_by_phone(db, phone)
    if not requester:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired code.",
        )

    requester.hashed_password = hash_password(pw)
    db.commit()
    return {"message": "Password reset successfully. You can now log in."}


@router.post("/verify-phone")
def verify_phone(payload: VerifyCodeRequest, db: Session = Depends(get_db)):
    phone = normalize_phone(payload.phone_number)
    _limit_code_attempts(phone)
    if not _verify_code(db, phone, payload.code, "signup", role="requester"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    requester = get_requester_by_phone(db, phone)
    if not requester:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requester not found.")
    requester.email_verified = True
    # phone_verified remains the access gate in dependencies.py;
    # email OTP is now what satisfies it.
    requester.phone_verified = True
    db.commit()

    return {"message": "Email verified successfully."}


@router.post("/resend-code")
def resend_code(req: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Send a fresh signup code to an unverified account.

    The response is identical whether or not the account exists or is already
    verified, so it cannot be used to enumerate accounts.
    """
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)
    phone = normalize_phone(req.phone_number)
    check_rate_limit(f"resend:requester:{phone}")

    requester = None
    for candidate in phone_variants(req.phone_number):
        requester = get_requester_by_phone(db, candidate)
        if requester:
            break
    if requester is not None and not requester.phone_verified and requester.email:
        code = f"{secrets.randbelow(1_000_000):06d}"
        _store_code(db, phone, code, "signup", role="requester")
        _email_code(
            requester.email,
            "Your Blood-Coord verification code",
            f"Your Blood-Coord verification code is {code}. It expires in 10 minutes.",
        )
        logger.info("[REQUESTER RESEND] Verification code generated for %s", phone)
    return {"message": "If this account is awaiting verification, a new code has been sent to its email."}
