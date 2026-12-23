"""Replace phone authentication fields with email fields

Revision ID: 20261222_email_auth
Revises:
Create Date: 2026-12-22
"""

from alembic import op
from sqlalchemy import inspect

revision = "20261222_email_auth"
down_revision = None
branch_labels = None
depends_on = None


def _table_columns() -> dict[str, set[str]]:
    inspector = inspect(op.get_bind())
    return {
        table: {column["name"] for column in inspector.get_columns(table)}
        for table in ("donors", "requesters", "verification_codes")
        if inspector.has_table(table)
    }


def upgrade() -> None:
    columns = _table_columns()
    renames = (
        ("donors", "phone_number", "email"),
        ("donors", "phone_verified", "email_verified"),
        ("requesters", "phone_number", "email"),
        ("requesters", "phone_verified", "email_verified"),
        ("verification_codes", "phone_number", "email"),
    )
    for table, old_name, new_name in renames:
        if old_name in columns.get(table, set()) and new_name not in columns.get(table, set()):
            with op.batch_alter_table(table) as batch_op:
                batch_op.alter_column(old_name, new_column_name=new_name)


def downgrade() -> None:
    columns = _table_columns()
    renames = (
        ("verification_codes", "email", "phone_number"),
        ("requesters", "email_verified", "phone_verified"),
        ("requesters", "email", "phone_number"),
        ("donors", "email_verified", "phone_verified"),
        ("donors", "email", "phone_number"),
    )
    for table, old_name, new_name in renames:
        if old_name in columns.get(table, set()) and new_name not in columns.get(table, set()):
            with op.batch_alter_table(table) as batch_op:
                batch_op.alter_column(old_name, new_column_name=new_name)
