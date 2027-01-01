"""Create Phase II public and student schemas.

Revision ID: 0001_phase2
Revises:
"""
from alembic import op

from backend.app.database.base import Base
from backend.app.database import models  # noqa: F401

revision = "0001_phase2"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    bind.exec_driver_sql(
        "CREATE SCHEMA IF NOT EXISTS student"
    )

    # Create Phase II tables except document_chunks.
    tables = [
        table
        for table in Base.metadata.sorted_tables
        if table.name != "document_chunks"
    ]

    Base.metadata.create_all(
        bind=bind,
        tables=tables,
        checkfirst=True,
    )

def downgrade() -> None:
    bind = op.get_bind()
    # Destructive: this migration owns the Phase II tables in these schemas.
    Base.metadata.drop_all(bind=bind, checkfirst=True)
    bind.exec_driver_sql("DROP SCHEMA IF EXISTS student")
