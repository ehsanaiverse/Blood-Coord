"""Lightweight Upstash Redis REST client using httpx."""

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

_http_client: httpx.Client | None = None


def is_upstash_configured() -> bool:
    return bool(
        settings.UPSTASH_REDIS_REST_URL.strip()
        and settings.UPSTASH_REDIS_REST_TOKEN.strip()
    )


def _get_client() -> httpx.Client:
    global _http_client
    if _http_client is None:
        _http_client = httpx.Client(timeout=2.5)
    return _http_client


def redis_command(*args: Any) -> Any | None:
    """Execute a single Redis command via Upstash REST API. Returns None on failure/unconfigured."""
    if not is_upstash_configured():
        return None

    url = settings.UPSTASH_REDIS_REST_URL.strip().rstrip("/")
    token = settings.UPSTASH_REDIS_REST_TOKEN.strip()

    try:
        response = _get_client().post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json=list(args),
        )
        if response.status_code >= 400:
            logger.warning("Upstash Redis HTTP %s: %s", response.status_code, response.text)
            return None
        data = response.json()
        if isinstance(data, dict) and "error" in data:
            logger.warning("Upstash Redis error: %s", data["error"])
            return None
        return data.get("result") if isinstance(data, dict) else None
    except Exception as exc:
        logger.warning("Upstash Redis request failed: %s", exc)
        return None
