"""Chat request/response schemas."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    application_id: Optional[UUID] = None
    language: str = "en"


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    application_id: Optional[str] = None
    certificate_type: Optional[str] = None
    current_step: Optional[str] = None
    pending_questions: list[str] = []
    suggested_documents: list[str] = []
