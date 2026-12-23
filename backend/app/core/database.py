# SQLAlchemy engine/session with retry logic

import logging
import uuid
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import inspect, text

from app.core.config import settings

logger = logging.getLogger(__name__)

# check_same_thread only needed for sqlite; harmless to set conditionally
connect_args = (
    {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
)

# Remote Postgres providers (e.g. Neon) close idle SSL connections server-side,
# which surfaces as "SSL connection has been closed unexpectedly" when a stale
# pooled connection is reused. pool_pre_ping validates each checkout and
# transparently reconnects; pool_recycle bounds connection age as a backstop.
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=280,
    pool_size=5,
    max_overflow=5,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """Provide a SQLAlchemy session and always release it cleanly."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_email_auth_schema() -> None:
    """Migrate legacy SQLite phone auth columns before app startup queries run."""
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    table_columns = {
        table: {column["name"] for column in inspector.get_columns(table)}
        for table in ("donors", "requesters", "verification_codes")
        if inspector.has_table(table)
    }

    renames = (
        ("donors", "phone_number", "email"),
        ("donors", "phone_verified", "email_verified"),
        ("requesters", "phone_number", "email"),
        ("requesters", "phone_verified", "email_verified"),
        ("verification_codes", "phone_number", "email"),
    )

    with engine.begin() as connection:
        for table, old_name, new_name in renames:
            columns = table_columns.get(table, set())
            if old_name in columns and new_name not in columns:
                connection.execute(text(
                    f'ALTER TABLE "{table}" RENAME COLUMN "{old_name}" TO "{new_name}"'
                ))


def backfill_donation_records(bind=None) -> None:
    """Snapshot any existing COMPLETED donor requests into donation_records.

    Works with a SQLAlchemy Connection (Alembic migration) or the app engine
    (startup) so both paths run the same backfill.
    """
    if bind is None:
        with engine.begin() as connection:
            _backfill_donation_records(connection)
    else:
        _backfill_donation_records(bind)


def _backfill_donation_records(connection) -> None:
    existing = {
        (row[0], row[1])
        for row in connection.execute(
            text("SELECT donor_id, blood_request_id FROM donation_records")
        ).all()
    }
    rows = connection.execute(
        text(
            """
            SELECT dr.donor_id, br.id, br.public_id, br.hospital, br.address,
                   br.blood_type, br.units_needed, r.name,
                   COALESCE(dr.completed_at, br.created_at)
            FROM donor_requests dr
            JOIN blood_requests br ON br.id = dr.blood_request_id
            JOIN requesters r ON r.id = br.requester_id
            WHERE dr.status = 'COMPLETED'
            """
        )
    ).all()
    for (
        donor_id, br_id, br_public_id, hospital, address,
        blood_type, units, recipient_name, completed_at,
    ) in rows:
        if (donor_id, br_id) in existing:
            continue
        connection.execute(
            text(
                """
                INSERT INTO donation_records
                    (public_id, donor_id, blood_request_id, blood_request_public_id,
                     hospital, address, blood_type, units, recipient_name, completed_at)
                VALUES (:public_id, :donor_id, :blood_request_id, :blood_request_public_id,
                        :hospital, :address, :blood_type, :units, :recipient_name, :completed_at)
                """
            ),
            {
                "public_id": str(uuid.uuid4()),
                "donor_id": donor_id,
                "blood_request_id": br_id,
                "blood_request_public_id": br_public_id,
                "hospital": hospital,
                "address": address,
                "blood_type": blood_type,
                "units": units,
                "recipient_name": recipient_name,
                "completed_at": completed_at,
            },
        )
