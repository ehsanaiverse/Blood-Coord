import hmac
import logging
import secrets
import smtplib
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.validation import (
    EMAIL_ERROR,
    normalize_gmail,
    validate_password_strength,
)
from app.core.database import get_db
from app.core.email import send_otp_email
from app.core.security import blacklist_token, create_access_token, create_refresh_token, decode_refresh_token, verify_password
from app.core.utils import utcnow_naive
from app.crud.account import (
    DELETE_ACCOUNT_PURPOSE,
    delete_requester_account,
    ensure_password_unique_across_roles,
    find_account_role,
    find_valid_code_role,
    reset_password_for_email,
)
from app.crud.requester import create_requester, get_requester_by_email
from app.dependencies import get_current_requester
from app.models.requester import Requester
from app.models.verification_code import VerificationCode
from app.rate_limit import check_rate_limit, reset_rate_limit
from app.schemas.requester import RequesterSignup, RequesterSignupResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/requester-auth", tags=["requester-auth"])
OTP_MAX_ATTEMPTS = 5
OTP_VERIFY_MAX_ATTEMPTS = 5


def _check_otp_rate_limit(email: str) -> None:
    check_rate_limit(f"otp:{email}", max_attempts=OTP_MAX_ATTEMPTS)


def _check_otp_verify_rate_limit(email: str) -> None:
    check_rate_limit(f"otp_verify:{email}", max_attempts=OTP_VERIFY_MAX_ATTEMPTS)


class EmailRequest(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_gmail(value)


class VerifyCodeRequest(BaseModel):
    email: str
    code: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_gmail(value)


class ResetPasswordRequest(BaseModel):
    email: str
    code: str
    new_password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_gmail(value)


def _normalize_login_email(email: str) -> str:
    try:
        return normalize_gmail(email)
    except ValueError:
        raise HTTPException(status_code=400, detail=EMAIL_ERROR)


def _send_code(email: str, code: str, purpose: str) -> None:
    try:
        send_otp_email(email, code, purpose)
    except (smtplib.SMTPException, OSError):
        logger.exception("Failed to send verification email to %s", email)
        raise HTTPException(status_code=503, detail="Could not send verification email. Please try again.")


def _generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _store_code(db: Session, email: str, code: str, purpose: str,
                role: str = "requester") -> None:
    db.query(VerificationCode).filter(
        VerificationCode.email == email,
        VerificationCode.purpose == purpose,
        VerificationCode.role == role,
    ).delete()
    db.add(VerificationCode(email=email, code=code, purpose=purpose, role=role,
                            expires_at=utcnow_naive() + timedelta(minutes=10)))
    db.commit()


def _verify_code(db: Session, email: str, code: str, purpose: str, consume: bool = True) -> bool:
    entry = db.query(VerificationCode).filter(
        VerificationCode.email == email,
        VerificationCode.purpose == purpose,
        VerificationCode.role == "requester",
        VerificationCode.used == False,
    ).order_by(VerificationCode.created_at.desc()).first()
    if not entry:
        return False
    expires_at = entry.expires_at
    if expires_at.tzinfo is not None:
        expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
    if utcnow_naive() > expires_at:
        db.delete(entry)
        db.commit()
        return False
    if not hmac.compare_digest(entry.code, code):
        return False
    if consume:
        entry.used = True
        db.commit()
    return True


def _limit_code_attempts(email: str) -> None:
    """Per-account cap on guesses (any IP) so a 6-digit code cannot be brute-forced."""
    check_rate_limit(f"otp:requester:{email}")


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie("requester_access_token", access_token, httponly=True, secure=settings.COOKIE_SECURE,
                        samesite=settings.COOKIE_SAMESITE, max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                        domain=settings.COOKIE_DOMAIN)
    response.set_cookie("requester_refresh_token", refresh_token, httponly=True, secure=settings.COOKIE_SECURE,
                        samesite=settings.COOKIE_SAMESITE, max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
                        domain=settings.COOKIE_DOMAIN, path="/api/v1/requester-auth/refresh")


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("requester_access_token", domain=settings.COOKIE_DOMAIN,
                           secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)
    response.delete_cookie("requester_refresh_token", domain=settings.COOKIE_DOMAIN, path="/api/v1/requester-auth/refresh",
                           secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)
    # Legacy shared cookie from before role-scoped sessions.
    response.delete_cookie("access_token", domain=settings.COOKIE_DOMAIN,
                           secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)
    response.delete_cookie("refresh_token", domain=settings.COOKIE_DOMAIN, path="/api/v1/requester-auth/refresh",
                           secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)


@router.post("/signup", response_model=RequesterSignupResponse, status_code=201)
def signup_requester(requester_in: RequesterSignup, db: Session = Depends(get_db)):
    email = requester_in.email.strip().lower()
    _check_otp_rate_limit(email)
    existing = get_requester_by_email(db, email)
    if existing and existing.email_verified:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Please sign in.",
        )
    try:
        ensure_password_unique_across_roles(db, email, requester_in.password, "requester")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if existing:
        # Resume an unverified signup: fresh code, stored details untouched.
        code = _generate_code()
        _store_code(db, email, code, "signup")
        _send_code(email, code, "signup")
        return {"requester": existing, "message": "A new verification code has been sent to your email."}
    requester = create_requester(db, requester_in)
    code = _generate_code()
    _store_code(db, email, code, "signup")
    try:
        _send_code(email, code, "signup")
    except HTTPException:
        # Don't leave an unverifiable account behind: the user must be able to retry signup.
        db.query(VerificationCode).filter(
            VerificationCode.email == email, VerificationCode.role == "requester"
        ).delete()
        db.delete(requester)
        db.commit()
        raise
    return {"requester": requester, "message": "Signup successful. Please verify your email."}


@router.post("/login")
def login(response: Response, form_data: OAuth2PasswordRequestForm = Depends(),
          db: Session = Depends(get_db)):
    email = _normalize_login_email(form_data.username)
    check_rate_limit(f"login:{email}")
    requester = get_requester_by_email(db, email)
    if not requester or not verify_password(form_data.password, requester.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password",
                            headers={"WWW-Authenticate": "Bearer"})
    if not requester.email_verified:
        raise HTTPException(status_code=403, detail="Email verification required. Please verify your email before signing in.")
    reset_rate_limit(f"login:{email}")
    token_data = {"sub": str(requester.public_id), "role": "requester"}
    access = create_access_token(data=token_data)
    _set_auth_cookies(response, access, create_refresh_token(data=token_data))
    return {"access_token": access, "token_type": "bearer"}


@router.post("/refresh")
def refresh_token(request: Request, response: Response, db: Session = Depends(get_db)):
    refresh = request.cookies.get("requester_refresh_token")
    if not refresh:
        raise HTTPException(status_code=401, detail="Refresh token not found")
    payload = decode_refresh_token(refresh)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    from app.crud.requester import get_requester_by_public_id
    requester = get_requester_by_public_id(db, payload.get("sub"))
    if not requester:
        raise HTTPException(status_code=401, detail="Requester not found")
    blacklist_token(refresh)
    token_data = {"sub": str(requester.public_id), "role": "requester"}
    access = create_access_token(data=token_data)
    refresh_token_new = create_refresh_token(data=token_data)
    _set_auth_cookies(response, access, refresh_token_new)
    return {"access_token": access, "token_type": "bearer"}


@router.post("/logout")
def logout(request: Request, response: Response):
    refresh = request.cookies.get("requester_refresh_token") or request.cookies.get("refresh_token")
    if refresh:
        blacklist_token(refresh)
    access = request.cookies.get("requester_access_token") or request.cookies.get("access_token")
    if not access:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            access = auth_header[7:].strip()
    if access:
        blacklist_token(access)
    _clear_auth_cookies(response)
    return {"message": "Logged out"}


@router.post("/forgot-password")
def forgot_password(req: EmailRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    _check_otp_rate_limit(email)
    # Identical response whether or not the account exists, so this
    # endpoint cannot be used to enumerate registered emails. The role is
    # still resolved across both tables so a reset started from the wrong
    # role page reaches the account that owns the email.
    role = find_account_role(db, email, "requester")
    if role is not None:
        code = _generate_code()
        _store_code(db, email, code, "reset", role=role)
        _send_code(email, code, "reset")
    return {"message": "If an account exists for this email, a verification code has been sent."}


@router.post("/resend-otp")
def resend_otp(req: EmailRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    _check_otp_rate_limit(email)
    if not get_requester_by_email(db, email):
        raise HTTPException(status_code=404, detail="No account found with this email.")
    code = _generate_code()
    _store_code(db, email, code, "signup")
    _send_code(email, code, "signup")
    return {"message": "A new verification code has been sent to your email."}


@router.post("/resend-code")
def resend_code(req: EmailRequest, request: Request, db: Session = Depends(get_db)):
    """Send a fresh signup code to an unverified account.

    The response is identical whether or not the account exists or is already
    verified, so it cannot be used to enumerate accounts.
    """
    email = req.email.strip().lower()
    _check_otp_rate_limit(email)
    check_rate_limit(f"resend:requester:{email}")
    requester = get_requester_by_email(db, email)
    if requester is not None and not requester.email_verified:
        code = _generate_code()
        _store_code(db, email, code, "signup")
        _send_code(email, code, "signup")
    return {"message": "If this account is awaiting verification, a new code has been sent to its email."}


@router.post("/verify-reset-code")
def verify_reset_code(req: VerifyCodeRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    _check_otp_rate_limit(email)
    _check_otp_verify_rate_limit(email)
    if find_valid_code_role(db, email, req.code.strip(), "reset", consume=False) is None:
        raise HTTPException(status_code=400, detail="Invalid or expired code.")
    reset_rate_limit(f"otp_verify:{email}")
    return {"message": "Code verified. You may now reset your password."}


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    _check_otp_rate_limit(email)
    _check_otp_verify_rate_limit(email)
    try:
        validate_password_strength(req.new_password)
        reset_password_for_email(db, email, req.code.strip(), req.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    reset_rate_limit(f"otp_verify:{email}")
    return {"message": "Password reset successfully. You can now log in."}


@router.post("/verify-email")
def verify_email(payload: VerifyCodeRequest, response: Response, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    _check_otp_rate_limit(email)
    _check_otp_verify_rate_limit(email)
    requester = get_requester_by_email(db, email)
    if not requester:
        raise HTTPException(status_code=404, detail="Requester not found.")
    if not _verify_code(db, email, payload.code.strip(), "signup"):
        raise HTTPException(status_code=400, detail="Invalid or expired verification code.")
    reset_rate_limit(f"otp_verify:{email}")
    requester.email_verified = True
    db.commit()
    # Start the session here so the frontend never needs to keep the
    # signup password in browser storage for an auto-login.
    token_data = {"sub": str(requester.public_id), "role": "requester"}
    _set_auth_cookies(response, create_access_token(data=token_data), create_refresh_token(data=token_data))
    return {"message": "Email verified successfully."}


class DeleteAccountCodeRequest(BaseModel):
    code: str


@router.post("/request-account-deletion")
def request_account_deletion(
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    """Send a 6-digit deletion confirmation code to the signed-in requester's own email."""
    email = current_requester.email
    _check_otp_rate_limit(email)
    code = _generate_code()
    _store_code(db, email, code, DELETE_ACCOUNT_PURPOSE)
    _send_code(email, code, DELETE_ACCOUNT_PURPOSE)
    return {
        "message": "A verification code has been sent to your email.",
        "email": email,
    }


@router.post("/verify-account-deletion")
def verify_account_deletion(
    payload: DeleteAccountCodeRequest,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    """Check the deletion code against the current requester's email without consuming it."""
    _check_otp_rate_limit(current_requester.email)
    _check_otp_verify_rate_limit(current_requester.email)
    if not _verify_code(
        db, current_requester.email, payload.code.strip(), DELETE_ACCOUNT_PURPOSE, consume=False
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired code.")
    reset_rate_limit(f"otp_verify:{current_requester.email}")
    return {"message": "Code verified. You may now delete your account.", "verified": True}


@router.post("/confirm-account-deletion")
def confirm_account_deletion(
    payload: DeleteAccountCodeRequest,
    request: Request,
    response: Response,
    current_requester: Requester = Depends(get_current_requester),
    db: Session = Depends(get_db),
):
    """Verify the code and permanently delete the requester account and its data."""
    _check_otp_rate_limit(current_requester.email)
    _check_otp_verify_rate_limit(current_requester.email)
    if not _verify_code(
        db, current_requester.email, payload.code.strip(), DELETE_ACCOUNT_PURPOSE, consume=True
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired code.")
    reset_rate_limit(f"otp_verify:{current_requester.email}")

    delete_requester_account(db, current_requester)

    refresh = request.cookies.get("requester_refresh_token")
    if refresh:
        blacklist_token(refresh)
    _clear_auth_cookies(response)
    return {"message": "Account deleted successfully."}
