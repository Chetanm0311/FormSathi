"""Chat session management and LangGraph orchestrator bridge.

The conversation layer has exactly two jobs:
  1. Maintain the per-session state dict (in-process, fine for the demo).
  2. Translate HTTP request → FormSathiState → LangGraph orchestrator → HTTP response.

All routing, eligibility, document-checking and LLM calls live in the agents and validators,
NOT here.  This module is intentionally thin.

Session lifecycle:
  IDENTIFYING ─▶ COLLECTING ─▶ AWAITING_DOCUMENTS ─▶ READY_TO_SUBMIT ─▶ SUBMITTED
                     │
                     └──▶ NOT_ELIGIBLE  (deterministic rules said no)

Sessions live in a process-level dict. A server restart drops them; the API returns 410
and the UI starts over. In production, persist them to PostgreSQL.
"""

import json
import re
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage

from app.agents.orchestrator import orchestrator
from app.agents.state import FormSathiState
from app.core.logging import logger
from app.validation.chat_input import (
    ELIGIBILITY_FIELDS,
    FIELD_ORDER,
    FIELD_SPECS,
    format_value,
    looks_like_question,
    normalize_lang,
    parse_income,
    parse_state,
    t,
)
from app.validation.checklist import build_document_checklist
from app.validation.eligibility import evaluate_eligibility
from app.validation.form_mapping import map_form_fields
from app.validation.models import CertificateType, UserProfile, WorkflowStep
from app.validation.rules import load_rules
from app.validation.service_detection import detect_certificate_type

# ── Stage constants ────────────────────────────────────────────────────────────

STAGE_IDENTIFYING = "IDENTIFYING"
STAGE_COLLECTING = "COLLECTING"
STAGE_AWAITING_DOCUMENTS = "AWAITING_DOCUMENTS"
STAGE_READY_TO_SUBMIT = "READY_TO_SUBMIT"
STAGE_SUBMITTED = "SUBMITTED"
STAGE_NOT_ELIGIBLE = "NOT_ELIGIBLE"

_UPLOAD_STAGES = (STAGE_COLLECTING, STAGE_AWAITING_DOCUMENTS, STAGE_READY_TO_SUBMIT)

# ── In-process session store ───────────────────────────────────────────────────

_SESSIONS: dict[str, dict] = {}

_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi (Devanagari)", "mr": "Marathi (Devanagari)"}


# ── Session helpers ────────────────────────────────────────────────────────────


def _create_session(session_id: str, user_id: str, language: str) -> dict:
    session = {
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        # LangGraph message list (LangChain BaseMessage objects)
        "lc_messages": [],
        # Plain {role, content} list for response serialisation
        "messages": [],
        "certificate_type": None,
        "stage": STAGE_IDENTIFYING,
        "current_step": WorkflowStep.GREETING.value,
        "user_profile": {},
        "awaiting_field": None,
        "eligible": False,
        "eligibility_result": None,
        "uploaded_documents": [],
        "validation_result": None,
        "application_id": None,
        "submission": None,
        "submitting": False,
    }
    _SESSIONS[session_id] = session
    return session


def get_session(session_id: str) -> Optional[dict]:
    return _SESSIONS.get(session_id)


def get_owned_session(session_id: str, user_id: str) -> Optional[dict]:
    session = _SESSIONS.get(session_id)
    return session if session and session["user_id"] == user_id else None


def clear_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)


# Sessions saved to the database hold plain JSON only. The LangChain message objects are
# rebuilt from the {role, content} history when a session is loaded.
_NOT_PERSISTED = ("lc_messages", "submitting")


def export_session(session: dict) -> dict:
    """A JSON-safe copy of the session, ready to store. (UUIDs/datetimes become strings.)"""
    plain = {k: v for k, v in session.items() if k not in _NOT_PERSISTED}
    return json.loads(json.dumps(plain, default=str))


def adopt_session(data: dict) -> dict:
    """Put a stored session back into memory as the working copy and return it."""
    session = dict(data)
    session["submitting"] = False  # a submit in flight died with the old process
    session["lc_messages"] = [
        (HumanMessage if m["role"] == "user" else AIMessage)(content=m["content"])
        for m in session.get("messages", [])[-20:]
    ]
    _SESSIONS[session["session_id"]] = session
    return session


def session_history(session: dict) -> list[dict]:
    """The conversation so far, for redrawing the chat after a refresh."""
    return [{"role": m["role"], "content": m["content"]} for m in session.get("messages", [])]


def _remember(session: dict, user_text: Optional[str], reply: str) -> None:
    if user_text is not None:
        session["messages"].append({"role": "user", "content": user_text})
    session["messages"].append({"role": "assistant", "content": reply})
    session["messages"] = session["messages"][-100:]


def _join(*parts: str) -> str:
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def _profile_model(profile: dict) -> UserProfile:
    return UserProfile(**{k: v for k, v in profile.items() if k in UserProfile.model_fields})


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip().lower()


def _pretty_type(document_type: str) -> str:
    return document_type.title()


# ── Session → FormSathiState bridge ───────────────────────────────────────────


def _session_to_state(session: dict, user_message: str) -> FormSathiState:
    """Build a FormSathiState snapshot from the current session dict."""
    lc_messages = list(session["lc_messages"])
    lc_messages.append(HumanMessage(content=user_message))
    return {
        "messages": lc_messages,
        "session_id": session["session_id"],
        "user_id": session["user_id"],
        "language": session["language"],
        "certificate_type": session["certificate_type"] or CertificateType.UNKNOWN.value,
        "application_id": session["application_id"],
        "current_step": session["current_step"],
        "user_profile": dict(session["user_profile"]),
        "eligibility_result": session["eligibility_result"],
        "uploaded_documents": list(session["uploaded_documents"]),
        "validation_result": session["validation_result"],
        "application_draft": None,
        "pending_questions": [],
        "suggested_documents": [],
        "error": None,
    }


def _merge_state_into_session(session: dict, result_state: FormSathiState) -> None:
    """Write LangGraph outputs back into the session dict."""
    new_cert = result_state.get("certificate_type")
    if new_cert and new_cert != CertificateType.UNKNOWN.value:
        session["certificate_type"] = new_cert
    if result_state.get("current_step"):
        session["current_step"] = result_state["current_step"]
    if result_state.get("user_profile"):
        session["user_profile"].update(result_state["user_profile"])
    if result_state.get("eligibility_result"):
        session["eligibility_result"] = result_state["eligibility_result"]
    if result_state.get("validation_result"):
        session["validation_result"] = result_state["validation_result"]
    if result_state.get("uploaded_documents"):
        session["uploaded_documents"] = result_state["uploaded_documents"]

    # Update LangGraph message list (keep last 20 for context window efficiency)
    session["lc_messages"] = list(result_state.get("messages", []))[-20:]


def _stage_from_step(step: str, session: dict) -> str:
    """Derive the UX stage from the workflow step."""
    if step == WorkflowStep.GREETING.value:
        return STAGE_IDENTIFYING
    if step in (WorkflowStep.ELIGIBILITY_PENDING.value,):
        return STAGE_COLLECTING
    if step == WorkflowStep.ELIGIBILITY_ASSESSED.value:
        elig = session.get("eligibility_result") or {}
        if elig.get("outcome") == "NOT_ELIGIBLE":
            return STAGE_NOT_ELIGIBLE
        return STAGE_COLLECTING
    if step in (
        WorkflowStep.DOCUMENTS_PENDING.value,
        WorkflowStep.DOCUMENTS_UPLOADED.value,
        WorkflowStep.DOCUMENTS_VALIDATED.value,
    ):
        return STAGE_AWAITING_DOCUMENTS
    if step in (WorkflowStep.AWAITING_APPROVAL.value, WorkflowStep.DRAFT_READY.value):
        return STAGE_READY_TO_SUBMIT
    if step in (WorkflowStep.READY_FOR_PORTAL.value, WorkflowStep.COMPLETE.value):
        return STAGE_SUBMITTED
    return session.get("stage", STAGE_IDENTIFYING)


# ── Field collection (still deterministic, pre-orchestrator) ──────────────────
# These handle the Q&A data collection that feeds eligibility and form fields.
# The orchestrator is called once the needed data is in state.


def _ask(session: dict, key: str, lang: str, step: WorkflowStep) -> str:
    session["awaiting_field"] = key
    session["stage"] = STAGE_COLLECTING
    session["current_step"] = step.value
    return t(f"q_{key}", lang)


def _advance_collection(session: dict, lang: str) -> Optional[str]:
    """Ask for the next missing field, or return None when collection is complete.

    This is called BEFORE the orchestrator so that the user profile is populated
    before eligibility / document nodes run.

    Returns None when ready for the orchestrator, a question string to ask next,
    or sets session["stage"] = STAGE_NOT_ELIGIBLE and returns None if ineligible.
    """
    cert = session["certificate_type"]
    if not cert:
        return None

    profile = session["user_profile"]

    # Phase 1: eligibility-required fields first (so we can fail fast)
    missing_for_rules = [k for k in ELIGIBILITY_FIELDS[cert] if k not in profile]
    if missing_for_rules:
        key = next(k for k in FIELD_ORDER[cert] if k in missing_for_rules)
        return _ask(session, key, lang, WorkflowStep.ELIGIBILITY_PENDING)

    # Phase 1b: run the deterministic eligibility check as soon as we have all required fields
    # This lets us fail fast (NOT_ELIGIBLE) before collecting remaining form fields.
    result = evaluate_eligibility(cert, _profile_model(profile))
    session["eligibility_result"] = result.model_dump()
    session["current_step"] = WorkflowStep.ELIGIBILITY_ASSESSED.value
    if result.outcome == "NOT_ELIGIBLE":
        session["stage"] = STAGE_NOT_ELIGIBLE
        session["eligible"] = False
        session["awaiting_field"] = None
        service_name = load_rules(cert)["service_name"]
        reasons = "; ".join(c.explanation for c in result.conditions if not c.satisfied)
        return t("not_eligible", lang, service=service_name, reasons=reasons)

    session["eligible"] = True

    # Phase 2: remaining form fields
    remaining = [k for k in FIELD_ORDER[cert] if k not in profile]
    if remaining:
        return _ask(session, remaining[0], lang, WorkflowStep.ELIGIBILITY_ASSESSED)

    # All fields collected — clear awaiting_field so orchestrator can proceed
    session["awaiting_field"] = None
    return None


def _apply_opportunistic(session: dict, text: str) -> None:
    """Conservatively pick up details volunteered alongside the certificate name."""
    profile = session["user_profile"]
    if parse_state(text) == "Maharashtra":
        profile["state"] = "Maharashtra"
    if session["certificate_type"] == CertificateType.NCL_CERT.value and re.search(
        r"income|earn|salary|उत्पन्न|आय|कमाई", text, re.IGNORECASE
    ):
        income = parse_income(text)
        if income is not None:
            profile["annual_family_income"] = income


# ── Main entry point ───────────────────────────────────────────────────────────


async def process_message(
    session_id: str,
    user_id: str,
    user_message: str,
    language: str = "en",
) -> dict:
    """Handle one chat turn. Returns a dict matching the ChatResponse schema.

    Flow:
      1. Guard: reject dead-ended sessions early.
      2. Service detection: deterministic keyword match.
      3. Field collection: ask for the next missing field if any.
      4. Orchestrator: once all fields are collected, invoke LangGraph.
      5. Merge results back into session and build response.
    """
    lang = normalize_lang(language)
    session = _SESSIONS.get(session_id) or _create_session(session_id, user_id, lang)
    session["language"] = lang
    text = user_message.strip()

    # ── 1. Guard ────────────────────────────────────────────────────────────
    if session["stage"] == STAGE_SUBMITTED:
        ref = (session["submission"] or {}).get("external_application_id", "")
        return build_response(session, t("already_submitted", lang, ref=ref))
    if session["stage"] == STAGE_NOT_ELIGIBLE:
        return build_response(session, t("not_eligible_followup", lang))

    # ── 2. Service detection + intent classification ─────────────────────────
    # When no certificate is identified yet, ALWAYS route through the navigation
    # agent — it does keyword detection AND LLM intent classification (APPLY vs
    # QUESTION). Doing keyword detection here would bypass intent classification
    # and incorrectly start the workflow for general questions.
    if not session["certificate_type"]:
        state = _session_to_state(session, text)
        result = await orchestrator.ainvoke(state)
        _merge_state_into_session(session, result)

        nav_reply = _last_ai_message(result) or t("choose_certificate", lang)

        if session.get("certificate_type"):
            # Nav agent just identified the cert with APPLY intent.
            # Opportunistically grab details from the same message, then ask
            # the first field question in the same turn.
            _apply_opportunistic(session, text)
            first_question = _advance_collection(session, lang)
            if first_question:
                # first_question may be the NOT_ELIGIBLE message itself
                reply = _join(nav_reply, first_question)
            else:
                reply = nav_reply
        else:
            # QUESTION intent or cert still unknown — just return the nav answer
            reply = nav_reply

        session["stage"] = session.get("stage", STAGE_IDENTIFYING)
        _remember(session, text, reply)
        return build_response(session, reply)

    # ── 3. Field collection (deterministic) ─────────────────────────────────

    if session["awaiting_field"]:
        key = session["awaiting_field"]
        if looks_like_question(text):
            # Side question — the orchestrator's navigation agent will answer it
            state = _session_to_state(session, text)
            result = await orchestrator.ainvoke(state)
            _merge_state_into_session(session, result)
            reply_parts = [_last_ai_message(result)]
            # Re-ask the field we were waiting for
            reply_parts.append(t(f"q_{key}", lang))
            reply = _join(*reply_parts)
            _remember(session, text, reply)
            return build_response(session, reply)
        else:
            value = FIELD_SPECS[key].parse(text)
            if value is None:
                # Couldn't understand — tell the user and re-ask the same field
                reply = _join(t(f"hint_{key}", lang), t(f"q_{key}", lang))
                _remember(session, text, reply)
                return build_response(session, reply)
            session["user_profile"][key] = value
            session["awaiting_field"] = None

    # Ask for the next field if collection isn't complete yet
    next_question = _advance_collection(session, lang)
    if next_question:
        reply = _join(t("ack", lang), next_question)
        _remember(session, text, reply)
        return build_response(session, reply)

    # ── 4. Orchestrator (all fields collected) ───────────────────────────────
    state = _session_to_state(session, text)
    result = await orchestrator.ainvoke(state)
    _merge_state_into_session(session, result)

    # Derive stage from the updated step
    session["stage"] = _stage_from_step(session["current_step"], session)

    # ── 5. Build response ───────────────────────────────────────────────────
    reply = _last_ai_message(result)
    if not reply:
        reply = t("choose_certificate", lang)

    # If documents are still missing, append a prompt
    if session["stage"] == STAGE_AWAITING_DOCUMENTS:
        cert = session["certificate_type"]
        checklist = build_document_checklist(cert, session["uploaded_documents"])
        if not checklist.is_complete:
            items = "\n".join(
                f"• {item['document_name']}"
                for item in checklist.checklist
                if item["status"] == "MISSING"
            )
            from app.core.config import settings  # noqa: PLC0415

            reply = _join(reply, t("docs_prompt", lang, mb=settings.max_upload_mb, items=items))

    _remember(session, text, reply)
    return build_response(session, reply)


def _last_ai_message(state: FormSathiState) -> str:
    """Extract the last AIMessage content from a LangGraph result state."""
    for msg in reversed(state.get("messages", [])):
        if isinstance(msg, AIMessage):
            return str(msg.content).strip()
    return ""


# ── Documents ──────────────────────────────────────────────────────────────────


def upload_block_reason(session: dict) -> Optional[str]:
    lang = session["language"]
    if not session["certificate_type"]:
        return t("upload_need_cert", lang)
    if session["stage"] == STAGE_SUBMITTED:
        ref = (session["submission"] or {}).get("external_application_id", "")
        return t("already_submitted", lang, ref=ref)
    if session["stage"] == STAGE_NOT_ELIGIBLE:
        return t("not_eligible_followup", lang)
    return None


def resolve_document_type(session: dict, requested: str) -> Optional[str]:
    rules = _rules_for(session.get("certificate_type"))
    if rules is None:
        return None
    wanted = _norm(requested)
    for group in rules.get("required_documents", {}).values():
        for option in group.get("options", []):
            if _norm(option) == wanted:
                return option
    return None


def _rules_for(certificate_type: Optional[str]) -> Optional[dict]:
    return load_rules(certificate_type) if certificate_type else None


def register_document(session: dict, doc: dict, note: Optional[str] = None) -> dict:
    lang = session["language"]
    session["uploaded_documents"].append(doc)
    received = t(
        "doc_received", lang, doc_type=_pretty_type(doc["document_type"]), filename=doc["filename"]
    )
    # Re-run checklist after attaching the new document
    cert = session["certificate_type"]
    if cert:
        checklist = build_document_checklist(cert, session["uploaded_documents"])
        session["validation_result"] = checklist.model_dump()
        if checklist.is_complete:
            session["stage"] = STAGE_READY_TO_SUBMIT
            session["current_step"] = WorkflowStep.AWAITING_APPROVAL.value
        else:
            session["stage"] = STAGE_AWAITING_DOCUMENTS
            session["current_step"] = WorkflowStep.DOCUMENTS_UPLOADED.value

    # Compute what to say next (reuse _advance_collection or show review)
    from app.core.config import settings  # noqa: PLC0415

    if cert and session["stage"] == STAGE_AWAITING_DOCUMENTS:
        checklist_result = build_document_checklist(cert, session["uploaded_documents"])
        items = "\n".join(
            f"• {item['document_name']}"
            for item in checklist_result.checklist
            if item["status"] == "MISSING"
        )
        next_prompt = t("docs_prompt", lang, mb=settings.max_upload_mb, items=items)
    elif session["stage"] == STAGE_READY_TO_SUBMIT:
        next_prompt = t("review_prompt", lang)
    else:
        next_prompt = ""

    reply = _join(received, note or "", next_prompt)
    _remember(session, None, reply)
    return build_response(session, reply)


def reject_document(session: dict, message: str) -> dict:
    lang = session["language"]
    # Re-compute what was still needed
    cert = session["certificate_type"]
    if cert:
        from app.core.config import settings  # noqa: PLC0415

        checklist_result = build_document_checklist(cert, session["uploaded_documents"])
        if not checklist_result.is_complete:
            items = "\n".join(
                f"• {item['document_name']}"
                for item in checklist_result.checklist
                if item["status"] == "MISSING"
            )
            next_prompt = t("docs_prompt", lang, mb=settings.max_upload_mb, items=items)
        else:
            next_prompt = t("review_prompt", lang)
    else:
        next_prompt = ""
    reply = _join(message, next_prompt)
    _remember(session, None, reply)
    return build_response(session, reply)


def remove_document(session: dict, document_id: str) -> Optional[dict]:
    lang = session["language"]
    removed = next(
        (d for d in session["uploaded_documents"] if d["document_id"] == document_id), None
    )
    if removed is None:
        return None
    session["uploaded_documents"].remove(removed)

    # Recompute checklist and update stage accordingly
    cert = session["certificate_type"]
    if cert:
        checklist = build_document_checklist(cert, session["uploaded_documents"])
        session["validation_result"] = checklist.model_dump()
        if not checklist.is_complete:
            session["stage"] = STAGE_AWAITING_DOCUMENTS
            session["current_step"] = WorkflowStep.DOCUMENTS_UPLOADED.value
        # If still complete after removal (unlikely), keep READY_TO_SUBMIT

    reply = _join(
        t("doc_removed", lang, doc_type=_pretty_type(removed["document_type"])),
        t("review_prompt", lang) if session["stage"] == STAGE_READY_TO_SUBMIT else "",
    )
    _remember(session, None, reply)
    return build_response(session, reply)


# ── Submission ─────────────────────────────────────────────────────────────────


def build_application_payload(session: dict) -> dict:
    cert = session["certificate_type"]
    docs = session["uploaded_documents"]
    draft = map_form_fields(cert, _profile_model(session["user_profile"]), docs)
    return {
        "service_code": cert,
        "form_fields": draft.form_fields,
        "missing_fields": draft.missing_fields,
        "ready": draft.ready_for_approval and session["stage"] == STAGE_READY_TO_SUBMIT,
        "documents": [
            {
                "document_id": d["document_id"],
                "document_type": d["document_type"],
                "filename": d["filename"],
            }
            for d in docs
        ],
    }


def try_begin_submit(session: dict) -> bool:
    if session["submitting"]:
        return False
    session["submitting"] = True
    return True


def end_submit(session: dict) -> None:
    session["submitting"] = False


def mark_submitted(session: dict, receipt: dict) -> dict:
    lang = session["language"]
    session["stage"] = STAGE_SUBMITTED
    session["current_step"] = WorkflowStep.COMPLETE.value
    session["awaiting_field"] = None
    session["application_id"] = receipt["application_id"]
    session["submission"] = receipt
    reply = t("submitted", lang, ref=receipt["external_application_id"])
    _remember(session, None, reply)
    return build_response(session, reply)


# ── Response builder ───────────────────────────────────────────────────────────


def _checklist_view(cert: str, session: dict) -> list[dict]:
    result = build_document_checklist(cert, session["uploaded_documents"])
    groups = load_rules(cert).get("required_documents", {})
    items = []
    for item in result.checklist:
        group = groups.get(item["requirement_type"], {})
        if group.get("group") == "ALL_MANDATORY":
            options = [item["document_name"]]
        else:
            options = list(group.get("options", []))
        items.append({**item, "options": options})
    return items


def build_response(session: dict, reply: str) -> dict:
    cert = session["certificate_type"]
    lang = session["language"]

    collected: list[dict] = []
    checklist: list[dict] = []
    if cert:
        profile = session["user_profile"]
        collected = [
            {
                "key": key,
                "label": t(f"label_{key}", lang),
                "value": format_value(key, profile[key], lang),
            }
            for key in FIELD_ORDER[cert]
            if key in profile
        ]
        checklist = _checklist_view(cert, session)

    return {
        "reply": reply,
        "session_id": session["session_id"],
        "application_id": session["application_id"],
        "certificate_type": cert,
        "current_step": session["current_step"],
        "stage": session["stage"],
        "collected": collected,
        "checklist": checklist,
        "documents": [
            {
                "document_id": d["document_id"],
                "document_type": d["document_type"],
                "filename": d["filename"],
                "verification_status": d["verification_status"],
            }
            for d in session["uploaded_documents"]
        ],
        "can_upload": session["stage"] in _UPLOAD_STAGES,
        "ready_to_submit": session["stage"] == STAGE_READY_TO_SUBMIT,
        "submission": session["submission"],
    }
