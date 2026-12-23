"""Add snapshot donation records that survive requester account deletion

Revision ID: 20261223_donation_records
Revises: 20261222_email_auth
Create Date: 2026-12-23
"""

from alembic import op
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, inspect

from app.core.database import backfill_donation_records

revision = "20261223_donation_records"
down_revision = "20261222_email_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not inspect(op.get_bind()).has_table("donation_records"):
        op.create_table(
            "donation_records",
            Column("id", Integer, primary_key=True, index=True),
            Column("public_id", String, index=True),
            Column("donor_id", Integer, ForeignKey("donors.id"), nullable=False, index=True),
            Column("blood_request_id", Integer, index=True),
            Column("blood_request_public_id", String),
            Column("hospital", String, nullable=False),
            Column("address", String),
            Column("blood_type", String, nullable=False),
            Column("units", Integer, nullable=False, default=1),
            Column("recipient_name", String, nullable=False, default=""),
            Column("completed_at", DateTime, nullable=False, index=True),
        )
    backfill_donation_records(op.get_bind())


def downgrade() -> None:
    op.drop_table("donation_records")
