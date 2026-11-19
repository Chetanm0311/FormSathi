"""Document verification agent: OCR a document, let the validator judge it, explain the result."""

from app.agents.document_verification_agent.agent import (  # noqa: F401
    _MESSAGES,
    MISMATCH,
    NEEDS_REVIEW,
    VERIFIED,
    DocumentVerdict,
    DocumentVerificationAgent,
    verdict_message,
    verify_document,
)

__all__ = [
    "DocumentVerificationAgent",
    "DocumentVerdict",
    "verdict_message",
    "verify_document",
    "VERIFIED",
    "NEEDS_REVIEW",
    "MISMATCH",
]
