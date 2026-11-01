"""Application lifecycle ORM models."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("government_services.id"), nullable=False, index=True
    )
    application_status: Mapped[str] = mapped_column(String(50), nullable=False, default="INITIATED")
    application_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    session_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Set when an admin approves or rejects the application.
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Latest report from the admin review agent (findings + recommendation). Advisory only.
    ai_review: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Present only for approved applications; the PDF is rendered from the stored record.
    certificate_number: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(  # noqa: F821
        "User", back_populates="applications", foreign_keys=[user_id]
    )
    service: Mapped["GovernmentService"] = relationship(  # noqa: F821
        "GovernmentService", back_populates="applications"
    )
    documents: Mapped[list["ApplicationDocument"]] = relationship(
        "ApplicationDocument", back_populates="application", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["ApplicationStatusHistory"]] = relationship(
        "ApplicationStatusHistory", back_populates="application", cascade="all, delete-orphan"
    )
    submission: Mapped["GovernmentSubmission | None"] = relationship(
        "GovernmentSubmission", back_populates="application", uselist=False
    )


class ApplicationDocument(Base):
    __tablename__ = "application_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_documents.id"), nullable=False
    )
    requirement_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    validation_status: Mapped[str] = mapped_column(String(50), default="PENDING")

    application: Mapped[Application] = relationship("Application", back_populates="documents")
    document: Mapped["UserDocument"] = relationship(  # noqa: F821
        "UserDocument", back_populates="application_documents"
    )


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    old_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    new_status: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[str] = mapped_column(String(100), default="SYSTEM")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship("Application", back_populates="status_history")


class GovernmentSubmission(Base):
    __tablename__ = "government_submissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    integration_mode: Mapped[str] = mapped_column(String(50), default="MOCK")
    external_application_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    submission_status: Mapped[str] = mapped_column(String(100), default="SIMULATED_PENDING")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    application: Mapped[Application] = relationship("Application", back_populates="submission")
