"""Chat request/response schemas."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.application import SubmitApplicationResponse


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: Optional[str] = None
    application_id: Optional[UUID] = None
    language: str = "en"


class ChatSubmitRequest(BaseModel):
    session_id: str


class CollectedField(BaseModel):
    """One piece of information the user has already given, ready for display."""

    key: str
    label: str
    value: str


class ChecklistItem(BaseModel):
    """One requirement on the document checklist.

    `options` lists the document types that satisfy it — the chat's upload picker
    offers exactly these, so what the user selects always matches the official rules.
    """

    requirement_type: str
    document_name: str
    status: str  # AVAILABLE | MISSING | NEEDS_REVIEW
    options: list[str] = []
    notes: Optional[str] = None


class UploadedDocument(BaseModel):
    document_id: str
    document_type: str
    filename: str
    verification_status: str


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    application_id: Optional[str] = None
    certificate_type: Optional[str] = None
    current_step: Optional[str] = None
    # IDENTIFYING | COLLECTING | AWAITING_DOCUMENTS | READY_TO_SUBMIT | SUBMITTED | NOT_ELIGIBLE
    stage: str = "IDENTIFYING"
    collected: list[CollectedField] = []
    checklist: list[ChecklistItem] = []
    documents: list[UploadedDocument] = []
    can_upload: bool = False
    ready_to_submit: bool = False
    submission: Optional[SubmitApplicationResponse] = None


class ChatRestoreResponse(ChatResponse):
    """A saved conversation: the usual snapshot plus the messages, to redraw after a refresh."""

    history: list[ChatMessage] = []
