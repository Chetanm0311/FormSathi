"""Conversational chat endpoints.

The whole application journey happens through these endpoints:

  POST   /chat                                     one conversation turn
  POST   /chat/upload                              attach a document inside the chat
  DELETE /chat/session/{id}/documents/{doc_id}     remove an attached document
  POST   /chat/submit                              user approves → send to the portal adapter
  DELETE /chat/session/{id}                        start over

Every response is a full ChatResponse snapshot (collected details, checklist, attached
documents, stage), so the UI just renders what it is given instead of tracking state.

Submitting stores the application in our database and hands it to the government portal
adapter. In demo mode that adapter is a simulator and everything is labelled SIMULATED.
"""

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.conversation_manager import (
    STAGE_READY_TO_SUBMIT,
    build_application_payload,
    clear_session,
    end_submit,
    get_owned_session,
    mark_submitted,
    process_message,
    register_document,
    remove_document,
    resolve_document_type,
    try_begin_submit,
    upload_block_reason,
)
from app.api.v1.dependencies import get_current_user
from app.core.logging import logger
from app.db.session import get_db
from app.models.document import UserDocument
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatSubmitRequest
from app.services.application_service import ApplicationService
from app.services.document_service import DocumentService
from app.storage.factory import get_storage_backend

router = APIRouter(prefix="/chat", tags=["chat"])


def _session_or_error(session_id: str, user: User) -> dict:
    session = get_owned_session(session_id, str(user.id))
    if session is None:
        # Unknown id (e.g. the server restarted) or someone else's session. 410 tells the
        # UI to start a fresh conversation; we never reveal which of the two it was.
        raise HTTPException(
            status_code=410,
            detail="This conversation has expired. Please start a new one.",
        )
    return session


@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest, current_user: User = Depends(get_current_user)):
    if req.session_id:
        _session_or_error(req.session_id, current_user)
        session_id = req.session_id
    else:
        session_id = str(uuid.uuid4())

    result = await process_message(
        session_id=session_id,
        user_id=str(current_user.id),
        user_message=req.message,
        language=req.language,
    )
    return ChatResponse(**result)


@router.post("/upload", response_model=ChatResponse, status_code=201)
async def upload_in_chat(
    session_id: str = Form(...),
    document_type: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Attach a document from inside the chat.

    `document_type` must be one of the official options for the chosen certificate (the
    checklist the chat returns lists them), so only valid document types are ever stored.
    """
    session = _session_or_error(session_id, current_user)

    blocked = upload_block_reason(session)
    if blocked:
        raise HTTPException(status_code=409, detail=blocked)

    official_type = resolve_document_type(session, document_type)
    if official_type is None:
        raise HTTPException(
            status_code=400,
            detail="That document type isn't accepted for this certificate. "
            "Please pick one from the checklist.",
        )

    svc = DocumentService()
    doc = await svc.save_upload(file, official_type, current_user, db)

    # Read the document in the background of this request. It is best-effort: if OCR is
    # not installed or fails, the document is still attached and the user can continue.
    extracted: dict = {}
    try:
        result = await svc.extract(doc)
        if result.extracted_fields:
            doc.extracted_data = result.extracted_fields
            doc.extraction_confidence = result.confidence
            doc.verification_status = "NEEDS_REVIEW" if result.needs_verification else "VERIFIED"
            await db.commit()
            extracted = result.extracted_fields
    except Exception as exc:
        logger.warning("Chat upload: OCR step failed for %s: %s", doc.id, exc)
        await db.rollback()

    snapshot = register_document(
        session,
        {
            "document_id": str(doc.id),
            "document_type": doc.document_type,
            "filename": doc.original_filename,
            "verification_status": doc.verification_status,
            "extracted_data": extracted or None,
        },
    )
    return ChatResponse(**snapshot)


@router.delete("/session/{session_id}/documents/{document_id}", response_model=ChatResponse)
async def remove_chat_document(
    session_id: str,
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a document the user attached by mistake."""
    session = _session_or_error(session_id, current_user)
    if session["stage"] == "SUBMITTED":
        raise HTTPException(status_code=409, detail="This application has already been submitted")

    snapshot = remove_document(session, str(document_id))
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Document is not attached to this conversation")

    doc = await db.scalar(
        select(UserDocument).where(
            UserDocument.id == document_id, UserDocument.user_id == current_user.id
        )
    )
    if doc:
        await get_storage_backend().delete(doc.storage_reference)
        doc.is_deleted = True
        await db.commit()
    return ChatResponse(**snapshot)


@router.post("/submit", response_model=ChatResponse)
async def submit_from_chat(
    req: ChatSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """The user's final approval: store the application in the DB and send it to the portal.

    Only possible when every detail is collected and every required document is attached.
    Safe against double-clicks: a second request while one is running is rejected, and a
    session that has already been submitted can't be submitted again.
    """
    session = _session_or_error(req.session_id, current_user)

    if session["stage"] != STAGE_READY_TO_SUBMIT:
        raise HTTPException(
            status_code=409,
            detail="The application isn't ready yet — some details or documents are still missing.",
        )
    if not try_begin_submit(session):
        raise HTTPException(status_code=409, detail="Your application is already being submitted.")

    try:
        payload = build_application_payload(session)
        if not payload["ready"]:
            raise HTTPException(
                status_code=409,
                detail="The application isn't complete: " + ", ".join(payload["missing_fields"]),
            )
        receipt = await ApplicationService().submit_new(user=current_user, payload=payload, db=db)
        snapshot = mark_submitted(session, receipt.model_dump())
    finally:
        end_submit(session)

    return ChatResponse(**snapshot)


@router.delete("/session/{session_id}", status_code=204)
async def reset_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
):
    """Clear a session — called when the user starts a new conversation."""
    if get_owned_session(session_id, str(current_user.id)) is not None:
        clear_session(session_id)
