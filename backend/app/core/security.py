# JWT auth, password hashing, token blacklist

from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import hashlib

import jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.redis_client import redis_command

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# LRU token blacklist — evicts oldest entries when at capacity.
# NOTE: In-memory only. Blacklisted tokens become valid again after a server
# restart (until they naturally expire). Use Redis-backed blacklist for
# production multi-worker deployments.
_token_blacklist: OrderedDict[str, None] = OrderedDict()
_BLACKLIST_MAX_SIZE = 10_000


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_minutes: int | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.REFRESH_SECRET_KEY, algorithm=settings.ALGORITHM)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def is_token_blacklisted(token: str) -> bool:
    if token in _token_blacklist:
        return True
    res = redis_command("GET", f"bl:{_token_hash(token)}")
    return res is not None


def decode_access_token(token: str) -> dict | None:
    if is_token_blacklisted(token):
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "access":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def decode_refresh_token(token: str) -> dict | None:
    if is_token_blacklisted(token):
        return None
    try:
        payload = jwt.decode(token, settings.REFRESH_SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "refresh":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def blacklist_token(token: str) -> None:
    """Add a token to both the persistent Redis blacklist and in-memory fallback."""
    if token in _token_blacklist:
        _token_blacklist.move_to_end(token)
    else:
        if len(_token_blacklist) >= _BLACKLIST_MAX_SIZE:
            _token_blacklist.popitem(last=False)
        _token_blacklist[token] = None

    ttl_seconds = max(settings.ACCESS_TOKEN_EXPIRE_MINUTES, settings.REFRESH_TOKEN_EXPIRE_MINUTES) * 60
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
        exp = unverified.get("exp")
        if isinstance(exp, (int, float)):
            remaining = int(exp - datetime.now(timezone.utc).timestamp())
            if remaining <= 0:
                return
            ttl_seconds = remaining
    except Exception:
        pass

    redis_command("SET", f"bl:{_token_hash(token)}", "1", "EX", ttl_seconds)
