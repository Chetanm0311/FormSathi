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

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.chat_assistant import (
    STAGE_READY_TO_SUBMIT,
    build_application_payload,
    build_response,
    clear_session,
    end_submit,
    get_owned_session,
    mark_submitted,
    process_message,
    register_document,
    reject_document,
    remove_document,
    resolve_document_type,
    session_history,
    try_begin_submit,
    upload_block_reason,
)
from app.agents.document_verification_agent import (
    MISMATCH,
    DocumentVerificationAgent,
    verdict_message,
)
from app.api.v1.dependencies import get_current_user
from app.core.logging import logger
from app.db.session import get_db
from app.models.document import UserDocument
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatRestoreResponse, ChatSubmitRequest
from app.services import chat_session_store
from app.services.application_service import ApplicationService
from app.services.document_service import DocumentService
from app.storage.factory import get_storage_backend

router = APIRouter(prefix="/chat", tags=["chat"])


async def _session_or_error(session_id: str, user: User, db: AsyncSession) -> dict:
    """The user's session: from memory, else reloaded from the database (e.g. after a restart)."""
    session = get_owned_session(session_id, str(user.id)) or await chat_session_store.load(
        db, session_id, str(user.id)
    )
    if session is None:
        # Unknown id or someone else's session. 410 tells the UI to start a fresh
        # conversation; we never reveal which of the two it was.
        raise HTTPException(
            status_code=410,
            detail="This conversation has expired. Please start a new one.",
        )
    return session


@router.get("/session/current", response_model=ChatRestoreResponse)
async def current_session(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """The user's most recent conversation, so the page can redraw it after a refresh."""
    session = await chat_session_store.latest(db, str(current_user.id))
    if session is None:
        return Response(status_code=204)
    history = session_history(session)
    last_reply = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), "")
    return ChatRestoreResponse(**build_response(session, last_reply), history=history)


@router.post("", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if req.session_id:
        await _session_or_error(req.session_id, current_user, db)
        session_id = req.session_id
    else:
        session_id = str(uuid.uuid4())

    result = await process_message(
        session_id=session_id,
        user_id=str(current_user.id),
        user_message=req.message,
        language=req.language,
    )
    await chat_session_store.save(db, get_owned_session(session_id, str(current_user.id)))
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
    session = await _session_or_error(session_id, current_user, db)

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

    # The verification agent reads the document (OCR), checks it looks like what the user says
    # it is, and checks the name on it belongs to this applicant. It never raises: if OCR is
    # unavailable the document is attached and flagged for the reviewing officer instead.
    applicant_name = session["user_profile"].get("name")
    fields, confidence, verdict = await DocumentVerificationAgent().run(doc, applicant_name)
    message = verdict_message(verdict, session["language"], doc.document_type, applicant_name)

    if verdict.status == MISMATCH:
        # Clearly someone else's ID. Don't keep it: delete the file and everything we read.
        try:
            await get_storage_backend().delete(doc.storage_reference)
            doc.is_deleted = True
            doc.extracted_data = None
            doc.verification_status = MISMATCH
            await db.commit()
        except Exception as exc:
            logger.warning("Chat upload: could not clean up rejected document %s: %s", doc.id, exc)
            await db.rollback()
        snapshot = reject_document(session, message)
        await chat_session_store.save(db, session)
        return ChatResponse(**snapshot)

    try:
        doc.extracted_data = {**fields, "verification": verdict.model_dump()}
        doc.extraction_confidence = confidence
        doc.verification_status = verdict.status
        await db.commit()
    except Exception as exc:
        logger.warning("Chat upload: could not save verification for %s: %s", doc.id, exc)
        await db.rollback()

    snapshot = register_document(
        session,
        {
            "document_id": str(doc.id),
            "document_type": doc.document_type,
            "filename": doc.original_filename,
            "verification_status": verdict.status,
            "extracted_data": fields or None,
        },
        note=message,
    )
    await chat_session_store.save(db, session)
    return ChatResponse(**snapshot)


@router.delete("/session/{session_id}/documents/{document_id}", response_model=ChatResponse)
async def remove_chat_document(
    session_id: str,
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a document the user attached by mistake."""
    session = await _session_or_error(session_id, current_user, db)
    if session["stage"] == "SUBMITTED":
        raise HTTPException(status_code=409, detail="This application has already been submitted")

    snapshot = remove_document(session, str(document_id))
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Document is not attached to this conversation")
    await chat_session_store.save(db, session)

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
    session = await _session_or_error(req.session_id, current_user, db)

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

    await chat_session_store.save(db, session)
    return ChatResponse(**snapshot)


@router.delete("/session/{session_id}", status_code=204)
async def reset_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Clear a session — called when the user starts a new conversation."""
    if get_owned_session(session_id, str(current_user.id)) is not None:
        clear_session(session_id)
    await chat_session_store.remove(db, session_id, str(current_user.id))
