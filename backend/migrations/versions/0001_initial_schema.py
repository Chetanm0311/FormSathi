"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2026-10-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("preferred_language", sa.String(10), server_default="en"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # user_profiles
    op.create_table(
        "user_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("state", sa.String(100)),
        sa.Column("district", sa.String(100)),
        sa.Column("address", sa.String(500)),
        sa.Column("profile_data", postgresql.JSONB),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )

    # government_services
    op.create_table(
        "government_services",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("service_code", sa.String(50), nullable=False, unique=True),
        sa.Column("service_name", sa.String(255), nullable=False),
        sa.Column("department", sa.String(255), server_default="Revenue Department"),
        sa.Column("official_url", sa.String(500)),
        sa.Column("description", sa.Text),
        sa.Column("time_limit_days", sa.Integer),
        sa.Column("designated_officer", sa.String(255)),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("last_verified_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_government_services_service_code", "government_services", ["service_code"])

    # service_requirements
    op.create_table(
        "service_requirements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requirement_type", sa.String(100), nullable=False),
        sa.Column("requirement_group", sa.String(50), server_default="ANY_ONE"),
        sa.Column("document_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("is_mandatory", sa.Boolean, server_default="false"),
        sa.Column("effective_from", sa.DateTime(timezone=True)),
        sa.Column("effective_until", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["service_id"], ["government_services.id"], ondelete="CASCADE"),
    )

    # user_documents
    op.create_table(
        "user_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_type", sa.String(100), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("storage_reference", sa.String(500), nullable=False),
        sa.Column("extracted_data", postgresql.JSONB),
        sa.Column("extraction_confidence", sa.Float),
        sa.Column("verification_status", sa.String(50), server_default="PENDING"),
        sa.Column("is_deleted", sa.Boolean, server_default="false"),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_user_documents_user_id", "user_documents", ["user_id"])

    # applications
    op.create_table(
        "applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_status", sa.String(50), nullable=False, server_default="INITIATED"),
        sa.Column("application_data", postgresql.JSONB),
        sa.Column("session_state", postgresql.JSONB),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["service_id"], ["government_services.id"]),
    )
    op.create_index("ix_applications_user_id", "applications", ["user_id"])

    # application_documents
    op.create_table(
        "application_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requirement_id", postgresql.UUID(as_uuid=True)),
        sa.Column("validation_status", sa.String(50), server_default="PENDING"),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
    )

    # application_status_history
    op.create_table(
        "application_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("old_status", sa.String(50)),
        sa.Column("new_status", sa.String(50), nullable=False),
        sa.Column("source", sa.String(100), server_default="SYSTEM"),
        sa.Column("notes", sa.Text),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
    )

    # government_submissions
    op.create_table(
        "government_submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("integration_mode", sa.String(50), server_default="MOCK"),
        sa.Column("external_application_id", sa.String(255)),
        sa.Column("submission_status", sa.String(100), server_default="SIMULATED_PENDING"),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("response_metadata", postgresql.JSONB),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
    )

    # knowledge_documents
    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("department", sa.String(255), server_default="Revenue Department"),
        sa.Column("service_code", sa.String(50)),
        sa.Column("source_url", sa.String(500)),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("document_version", sa.String(50)),
        sa.Column("publication_date", sa.DateTime(timezone=True)),
        sa.Column("last_verified_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
    )

    # audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("action", sa.String(255), nullable=False),
        sa.Column("resource_type", sa.String(100)),
        sa.Column("resource_id", sa.String(255)),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.Column("metadata", postgresql.JSONB),
    )

    # Seed government services
    op.execute("""
        INSERT INTO government_services (id, service_code, service_name, department, official_url, time_limit_days, designated_officer, is_active)
        VALUES
            (gen_random_uuid(), 'INCOME_CERT', 'Income Certificate', 'Revenue Department', 'https://aaplesarkar.mahaonline.gov.in/', 15, 'Nayab Tahsildar', true),
            (gen_random_uuid(), 'CASTE_CERT', 'Caste Certificate', 'Revenue Department', 'https://aaplesarkar.mahaonline.gov.in/', 45, 'Sub-Divisional Officer / Dy. Collector', true),
            (gen_random_uuid(), 'NCL_CERT', 'Non-Creamy Layer Certificate', 'Revenue Department', 'https://aaplesarkar.mahaonline.gov.in/', 21, 'Sub Divisional Officer', true)
    """)


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("knowledge_documents")
    op.drop_table("government_submissions")
    op.drop_table("application_status_history")
    op.drop_table("application_documents")
    op.drop_table("applications")
    op.drop_table("user_documents")
    op.drop_table("service_requirements")
    op.drop_table("government_services")
    op.drop_table("user_profiles")
    op.drop_table("users")
