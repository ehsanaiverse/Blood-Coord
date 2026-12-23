"""Rate limiter for auth endpoints.

Tries Redis first for multi-worker support; falls back to file-backed
single-process storage if Redis is unavailable.

NOTE: The file-backed fallback is NOT safe for multi-process deployments.
Each worker maintains its own in-memory state and periodically flushes to a
shared file, so limits are approximate. For production, set REDIS_URL to
enable the Redis-backed rate limiter.
"""

import json
import os
import tempfile
import threading
import time
from pathlib import Path

from fastapi import HTTPException, status

RATE_LIMIT_FILE = Path(tempfile.gettempdir()) / "blood_coord_rate_limit.json"
FLUSH_INTERVAL = 10
MAX_ENTRIES = 10_000

MAX_ATTEMPTS = 5
WINDOW_SECONDS = 300  # 5 minutes

# Try Redis for multi-worker support
_redis_client = None
try:
    import redis
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    _redis_client = redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=1)
    _redis_client.ping()
except Exception:
    _redis_client = None

_lock = threading.Lock()
_data: dict[str, list[float]] = {}
_last_flush = time.time()
_dirty = False

REDIS_PREFIX = "blood_coord:rate_limit:"


def _check_redis(ip: str, max_attempts: int = MAX_ATTEMPTS) -> bool:
    """Check rate limit via Redis. Returns True if allowed, raises 429 if not."""
    if _redis_client is None:
        return False
    key = f"{REDIS_PREFIX}{ip}"
    now = time.time()
    pipe = _redis_client.pipeline()
    pipe.zremrangebyscore(key, 0, now - WINDOW_SECONDS)
    pipe.zadd(key, {str(now): now})
    pipe.zcard(key)
    pipe.expire(key, WINDOW_SECONDS)
    _, _, count, _ = pipe.execute()
    if count > max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again in 5 minutes.",
        )
    return True


def _reset_redis(ip: str) -> bool:
    """Reset rate limit via Redis. Returns True if Redis is available."""
    if _redis_client is None:
        return False
    key = f"{REDIS_PREFIX}{ip}"
    _redis_client.delete(key)
    return True


# --- File-backed fallback (single-process) ---

def _load() -> None:
    global _data
    if _data:
        return
    try:
        if RATE_LIMIT_FILE.exists():
            raw = json.loads(RATE_LIMIT_FILE.read_text())
            _data = {k: v for k, v in raw.items() if isinstance(v, list)}
    except (json.JSONDecodeError, OSError):
        _data = {}


def _flush() -> None:
    global _last_flush, _dirty
    if not _dirty:
        return
    tmp = RATE_LIMIT_FILE.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(_data))
        os.replace(tmp, RATE_LIMIT_FILE)
        _last_flush = time.time()
        _dirty = False
    except OSError:
        pass


def _sweep(now: float) -> None:
    global _data
    for ip in list(_data):
        _data[ip] = [t for t in _data[ip] if now - t < WINDOW_SECONDS]
        if not _data[ip]:
            del _data[ip]
    while len(_data) > MAX_ENTRIES:
        oldest_ip = min(_data, key=lambda ip: _data[ip][-1] if _data[ip] else 0)
        del _data[oldest_ip]


def _maybe_flush() -> None:
    global _dirty
    now = time.time()
    if now - _last_flush >= FLUSH_INTERVAL and _dirty:
        _flush()


def check_rate_limit(ip: str, max_attempts: int = MAX_ATTEMPTS) -> None:
    """Raise 429 if too many attempts for this key."""
    if _check_redis(ip, max_attempts):
        return

    with _lock:
        _load()
        now = time.time()
        _sweep(now)
        attempts = _data.setdefault(ip, [])
        if len(attempts) >= max_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Try again in 5 minutes.",
            )
        _dirty = True
        _maybe_flush()
        attempts.append(now)


def reset_rate_limit(ip: str) -> None:
    """Clear rate limit after successful login."""
    if _reset_redis(ip):
        return

    with _lock:
        _load()
        _data.pop(ip, None)
        _dirty = True
        _maybe_flush()
