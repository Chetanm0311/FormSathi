"""User document ORM model.

The actual file bytes live in blob storage.
PostgreSQL stores only the storage_reference (a URI like s3://bucket/key
or local://uploads/filename).  Short-lived signed download URLs are
generated on demand so raw files are never exposed directly.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserDocument(Base):
    __tablename__ = "user_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(100), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    # ← ONLY the reference is stored here; bytes are in blob storage
    storage_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    extracted_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(50), default="PENDING")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="documents")  # noqa: F821
    application_documents: Mapped[list["ApplicationDocument"]] = relationship(  # noqa: F821
        "ApplicationDocument", back_populates="document"
    )
