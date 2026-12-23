# Shared model utilities

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy import String as GenericString

from app.core.database import engine


def utcnow_naive() -> datetime:
    """Current UTC time as a naive datetime, matching DateTime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def uuid_column():
    """Create a UUID column that works on both PostgreSQL and SQLite."""
    if engine.dialect.name == "postgresql":
        return Column(PG_UUID(as_uuid=True), unique=True, default=uuid.uuid4, index=True)
    return Column(GenericString(36), unique=True, default=lambda: str(uuid.uuid4()), index=True)
