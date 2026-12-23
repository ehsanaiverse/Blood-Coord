"""Make leftover phone_number columns nullable after the move to email auth

Databases created by the release that had both phone_number and email keep the
phone column (20261222_email_auth only renames it when email is missing). It is
NOT NULL there, so every new email-only signup would fail. The old values are
kept; only the constraint is relaxed.

Revision ID: 20261224_relax_phone
Revises: 20261223_donation_records
Create Date: 2026-12-24
"""

from alembic import op
from sqlalchemy import String, inspect

revision = "20261224_relax_phone"
down_revision = "20261223_donation_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = inspect(op.get_bind())
    for table in ("donors", "requesters"):
        if not inspector.has_table(table):
            continue
        columns = {column["name"]: column for column in inspector.get_columns(table)}
        if "email" in columns and "phone_number" in columns and not columns["phone_number"]["nullable"]:
            with op.batch_alter_table(table) as batch_op:
                batch_op.alter_column("phone_number", existing_type=String(), nullable=True)


def downgrade() -> None:
    # Email-only accounts have no phone number, so NOT NULL cannot be restored.
    pass
