"""Admin role and application review / certificate fields

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-01
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(20), nullable=False, server_default="citizen"),
    )

    op.add_column("applications", sa.Column("reviewed_by", postgresql.UUID(as_uuid=True)))
    op.add_column("applications", sa.Column("reviewed_at", sa.DateTime(timezone=True)))
    op.add_column("applications", sa.Column("review_notes", sa.Text))
    op.add_column("applications", sa.Column("certificate_number", sa.String(100)))
    op.add_column("applications", sa.Column("ai_review", postgresql.JSONB))
    op.create_foreign_key(
        "fk_applications_reviewed_by_users",
        "applications",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_applications_certificate_number", "applications", ["certificate_number"]
    )
    # The admin queue filters by status.
    op.create_index("ix_applications_status", "applications", ["application_status"])


def downgrade() -> None:
    op.drop_index("ix_applications_status", table_name="applications")
    op.drop_constraint("uq_applications_certificate_number", "applications", type_="unique")
    op.drop_constraint("fk_applications_reviewed_by_users", "applications", type_="foreignkey")
    op.drop_column("applications", "ai_review")
    op.drop_column("applications", "certificate_number")
    op.drop_column("applications", "review_notes")
    op.drop_column("applications", "reviewed_at")
    op.drop_column("applications", "reviewed_by")
    op.drop_column("users", "role")
