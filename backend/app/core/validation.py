# Shared email and password validation for auth flows

import re

GMAIL_PATTERN = r"^[A-Za-z0-9._%+-]+@gmail\.com$"
PASSWORD_MIN_LENGTH = 8

EMAIL_ERROR = "Only @gmail.com email addresses are supported."
PASSWORD_ERROR = (
    "Password must be at least 8 characters with uppercase, lowercase, a number, and a symbol."
)


def normalize_gmail(email: str) -> str:
    """Return a lowercased Gmail address or raise ValueError."""
    cleaned = email.strip().lower()
    if not re.fullmatch(GMAIL_PATTERN, cleaned):
        raise ValueError(EMAIL_ERROR)
    return cleaned


def validate_password_strength(password: str) -> str:
    """Require 8+ chars with uppercase, lowercase, a number, and a symbol."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(PASSWORD_ERROR)
    if not re.search(r"[a-z]", password) or not re.search(r"[A-Z]", password):
        raise ValueError(PASSWORD_ERROR)
    if not re.search(r"\d", password):
        raise ValueError(PASSWORD_ERROR)
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError(PASSWORD_ERROR)
    return password
