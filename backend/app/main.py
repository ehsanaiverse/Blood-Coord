# FastAPI app entrypoint

import logging
import secrets
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, engine, backfill_donation_records, ensure_email_auth_schema
from app.models import donor  # noqa: F401
from app.models import requester
from app.models import blood_request
from app.models import chat
from app.models import notification
from app.models import donor_request
from app.models import donation_record  # noqa: F401
from app.models import verification_code  # noqa: F401

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# For the prototype we create tables directly on startup.
# In production, use `alembic upgrade head` instead.
ensure_email_auth_schema()
Base.metadata.create_all(bind=engine)
try:
    with engine.begin() as _conn:
        if engine.dialect.name == "postgresql":
            _conn.execute(
                __import__("sqlalchemy").text(
                    "UPDATE chat_threads SET public_id = gen_random_uuid() WHERE public_id IS NULL"
                )
            )
except Exception:
    pass
backfill_donation_records()

# Heal chat threads created before public_id was set on the raw INSERT.
from app.core.database import SessionLocal  # noqa: E402
from app.crud.chat import backfill_thread_public_ids  # noqa: E402

with SessionLocal() as _db:
    _fixed = backfill_thread_public_ids(_db)
    if _fixed:
        logging.getLogger(__name__).info("Backfilled public_id on %d chat thread(s)", _fixed)

app = FastAPI(title="Blood Coord API", version="0.1.0")


class RequestBodyLimitMiddleware(BaseHTTPMiddleware):
    MAX_BODY_BYTES = 1_000_000  # 1MB

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.MAX_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "Request body too large"},
                    )
            except ValueError:
                pass

        # Reject chunked transfer encoding to prevent body size bypass
        transfer_encoding = request.headers.get("transfer-encoding", "")
        if "chunked" in transfer_encoding.lower():
            return JSONResponse(
                status_code=413,
                content={"detail": "Chunked transfer encoding not supported"},
            )

        return await call_next(request)


app.add_middleware(RequestBodyLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-CSRF-Token"],
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self' ws: wss:"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
        return response


app.add_middleware(SecurityHeadersMiddleware)


class CSRFMiddleware(BaseHTTPMiddleware):
    """Double-submit cookie CSRF protection for state-changing requests."""

    SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}

    async def dispatch(self, request: Request, call_next):
        if request.method not in self.SAFE_METHODS:
            cookie_token = request.cookies.get("csrf_token")
            header_token = request.headers.get("X-CSRF-Token")

            if not cookie_token or not header_token:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF token missing"},
                )
            if not secrets.compare_digest(cookie_token, header_token):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF token mismatch"},
                )

        response = await call_next(request)

        # Set new CSRF token on GET requests (initial) or rotate after state-changing requests
        should_set_token = (
            (request.method in self.SAFE_METHODS and "csrf_token" not in request.cookies)
            or request.method not in self.SAFE_METHODS
        )
        if should_set_token:
            csrf_token = secrets.token_hex(32)
            response.set_cookie(
                key="csrf_token",
                value=csrf_token,
                httponly=False,
                secure=settings.COOKIE_SECURE,
                samesite=settings.COOKIE_SAMESITE,
                max_age=3600,
                domain=settings.COOKIE_DOMAIN,
            )

        return response


app.add_middleware(CSRFMiddleware)

app.include_router(api_router, prefix="/api/v1")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logging.exception("Unhandled exception: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        loc = " -> ".join(str(l) for l in error["loc"])
        errors.append(f"{loc}: {error['msg']}")
    detail = "; ".join(errors)
    logging.warning("Validation error: %s %s - %s", request.method, request.url.path, detail)
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/health")
@app.get("/api/v1/health")
def health_check():
    return {"status": "ok"}


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.is_dir():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (STATIC_DIR / full_path).resolve()
        if full_path and candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(STATIC_DIR / "index.html"))
