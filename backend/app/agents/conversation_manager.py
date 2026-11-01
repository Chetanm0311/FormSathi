"""Guided, session-based conversation for FormSathi.

The conversation is a small state machine that the SERVER controls, so we always know
exactly what has been collected and what is still missing:

  IDENTIFYING ─▶ COLLECTING ─▶ AWAITING_DOCUMENTS ─▶ READY_TO_SUBMIT ─▶ SUBMITTED
                     │
                     └──▶ NOT_ELIGIBLE  (deterministic rules said no)

Who does what:
  * Deterministic code decides the next step: which question comes next, whether the
    applicant is eligible (the certificate agents' rules engine), which documents are
    still missing, and when the application is complete.
  * The LLM only writes a short, friendly lead-in — a greeting, a one-line explanation
    of the certificate, or an answer to a side question. It is never asked to extract
    data or to decide anything, and if it is unavailable the flow still works with
    scripted replies.

Sessions live in a process-level dict, which is fine for the hackathon demo (a server
restart drops them; the API then answers 410 and the UI starts over). In production,
persist them to PostgreSQL.
"""

import asyncio
import re
from typing import Any, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.chat_flow import (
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
from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.navigation_agent import detect_certificate_type
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import CertificateType, UserProfile, WorkflowStep
from app.core.config import settings
from app.core.llm import get_llm
from app.core.logging import logger

# ── Stages ────────────────────────────────────────────────────────────────────

STAGE_IDENTIFYING = "IDENTIFYING"
STAGE_COLLECTING = "COLLECTING"
STAGE_AWAITING_DOCUMENTS = "AWAITING_DOCUMENTS"
STAGE_READY_TO_SUBMIT = "READY_TO_SUBMIT"
STAGE_SUBMITTED = "SUBMITTED"
STAGE_NOT_ELIGIBLE = "NOT_ELIGIBLE"

_UPLOAD_STAGES = (STAGE_COLLECTING, STAGE_AWAITING_DOCUMENTS, STAGE_READY_TO_SUBMIT)

# ── State ─────────────────────────────────────────────────────────────────────

# session_id → state dict
_SESSIONS: dict[str, dict] = {}

_CERT_AGENTS = {
    CertificateType.INCOME_CERT.value: IncomeCertAgent(),
    CertificateType.CASTE_CERT.value: CasteCertAgent(),
    CertificateType.NCL_CERT.value: NonCreamlierAgent(),
}

_LLM_TIMEOUT_SECONDS = 25
_MAX_LLM_REPLY_CHARS = 700

_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi (Devanagari)", "mr": "Marathi (Devanagari)"}

# ── LLM lead-in ───────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are FormSathi, a friendly assistant that helps Indian citizens prepare Maharashtra \
government certificate applications (Income, Caste and Non-Creamy Layer) for the Aaple \
Sarkar portal. You are a preparation assistant, NOT the government portal.

Reply in {language}. Write 1-3 short sentences.

STRICT RULES:
- Do NOT ask the user for any information or documents and do not list steps. The \
application adds the next question itself.
- Never claim that anything has been submitted, approved, uploaded or verified. Only the \
application's own buttons do that.
- Use only the official rules below. If you don't know something, say so and point to the \
official Aaple Sarkar portal. Never invent eligibility rules, fees or procedures.

YOUR TASK THIS TURN: {task}

WHAT IS KNOWN ABOUT THIS SESSION:
{session_context}

OFFICIAL RULES:
{rules_context}
"""

_TASK_GREET = (
    "The user has not said which certificate they need yet. Greet them briefly, or answer "
    "their question about certificates."
)
_TASK_INTRO = (
    "The user just chose this certificate. In one or two sentences explain what it is for "
    "and how long it usually takes, using only the official rules."
)
_TASK_ANSWER = "The user asked a question in the middle of their application. Answer it briefly."


def _rules_context(agent: Optional[Any]) -> str:
    if agent is None:
        return "No certificate selected yet. Supported: Income, Caste, Non-Creamy Layer (NCL)."
    rules = agent.rules
    lines = [
        f"Certificate: {rules['service_name']}",
        f"Processing time: {rules['time_limit_days']} working days",
        f"Issuing officer: {rules['designated_officer']}",
        "Required documents:",
    ]
    for group, data in rules.get("required_documents", {}).items():
        options = data.get("options", [])
        shown = ", ".join(options[:6]) + ("..." if len(options) > 6 else "")
        kind = "all required" if data.get("group") == "ALL_MANDATORY" else "any one"
        lines.append(f"  {group.replace('_', ' ').title()} ({kind}): {shown}")
    return "\n".join(lines)


def _session_context(session: dict) -> str:
    """A privacy-conscious summary: what has been collected, never the values themselves.

    Names, addresses and income are deliberately NOT sent to the language model — it
    doesn't need them to write a friendly sentence, and with a hosted provider they
    would leave our system.
    """
    parts = []
    cert = session.get("certificate_type")
    if cert:
        parts.append(f"Certificate: {cert.replace('_', ' ')}")
    parts.append(f"Stage: {session.get('stage')}")
    collected = sorted(session.get("user_profile", {}))
    if collected:
        parts.append(f"Details already given: {', '.join(collected)}")
    docs = [d["document_type"] for d in session.get("uploaded_documents", [])]
    if docs:
        parts.append(f"Documents attached: {', '.join(docs)}")
    return "\n".join(parts)


def _clip(text: str) -> str:
    if len(text) <= _MAX_LLM_REPLY_CHARS:
        return text
    return text[:_MAX_LLM_REPLY_CHARS].rsplit(" ", 1)[0] + "…"


async def _llm_reply(session: dict, user_message: str, lang: str, task: str) -> str:
    """One short conversational reply from the LLM. Returns '' if it is unavailable."""
    try:
        system = _SYSTEM_PROMPT.format(
            language=_LANGUAGE_NAMES[lang],
            task=task,
            session_context=_session_context(session),
            rules_context=_rules_context(_CERT_AGENTS.get(session.get("certificate_type"))),
        )
        messages: list = [SystemMessage(content=system)]
        for m in session["messages"][-10:]:
            cls = HumanMessage if m["role"] == "user" else AIMessage
            messages.append(cls(content=m["content"]))
        messages.append(HumanMessage(content=user_message))

        response = await asyncio.wait_for(
            get_llm(temperature=0.3).ainvoke(messages), timeout=_LLM_TIMEOUT_SECONDS
        )
        return _clip(str(response.content).strip())
    except Exception as exc:  # LLM down / slow / misconfigured: the scripted flow carries on
        logger.warning("LLM unavailable (%s); using scripted reply", exc)
        return ""


# ── Session helpers ───────────────────────────────────────────────────────────


def _create_session(session_id: str, user_id: str, language: str) -> dict:
    session = {
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "messages": [],  # [{role, content}] — LLM context only
        "certificate_type": None,
        "stage": STAGE_IDENTIFYING,
        "current_step": WorkflowStep.GREETING.value,
        "user_profile": {},  # keys follow agents.state.UserProfile
        "awaiting_field": None,  # the field our last question asked for
        "eligible": False,
        "eligibility_result": None,
        "uploaded_documents": [],  # [{document_id, document_type, filename, verification_status, extracted_data}]
        "validation_result": None,
        "application_id": None,
        "submission": None,  # receipt dict once submitted
        "submitting": False,
    }
    _SESSIONS[session_id] = session
    return session


def get_session(session_id: str) -> Optional[dict]:
    return _SESSIONS.get(session_id)


def get_owned_session(session_id: str, user_id: str) -> Optional[dict]:
    """The session, but only if it belongs to this user."""
    session = _SESSIONS.get(session_id)
    return session if session and session["user_id"] == user_id else None


def clear_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)


def _remember(session: dict, user_text: Optional[str], reply: str) -> None:
    if user_text is not None:
        session["messages"].append({"role": "user", "content": user_text})
    session["messages"].append({"role": "assistant", "content": reply})
    session["messages"] = session["messages"][-20:]


def _join(*parts: str) -> str:
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def _profile_model(profile: dict) -> UserProfile:
    return UserProfile(**{k: v for k, v in profile.items() if k in UserProfile.model_fields})


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip().lower()


def _pretty_type(document_type: str) -> str:
    return document_type.title()


# ── The flow ──────────────────────────────────────────────────────────────────


def _ask(session: dict, key: str, lang: str, step: WorkflowStep) -> str:
    session["awaiting_field"] = key
    session["stage"] = STAGE_COLLECTING
    session["current_step"] = step.value
    return t(f"q_{key}", lang)


def _advance(session: dict, lang: str) -> str:
    """Work out the next step from the current state and return what to say next.

    Pure function of the session: eligibility inputs → eligibility → remaining details →
    documents → review. Called after every answer and every upload, so the conversation
    always moves to the right place whatever order things happen in.
    """
    cert = session["certificate_type"]
    agent = _CERT_AGENTS[cert]
    profile = session["user_profile"]
    service_name = agent.rules["service_name"]

    # 1. The details the eligibility rules need.
    missing_for_rules = [k for k in ELIGIBILITY_FIELDS[cert] if k not in profile]
    if missing_for_rules:
        key = next(k for k in FIELD_ORDER[cert] if k in missing_for_rules)
        return _ask(session, key, lang, WorkflowStep.ELIGIBILITY_PENDING)

    # 2. Deterministic eligibility.
    result = agent._evaluate_eligibility(_profile_model(profile))
    session["eligibility_result"] = result.model_dump()
    session["current_step"] = WorkflowStep.ELIGIBILITY_ASSESSED.value
    if result.outcome == "NOT_ELIGIBLE":
        session["stage"] = STAGE_NOT_ELIGIBLE
        session["eligible"] = False
        session["awaiting_field"] = None
        reasons = "; ".join(c.explanation for c in result.conditions if not c.satisfied)
        return t("not_eligible", lang, service=service_name, reasons=reasons)

    lead = ""
    if not session["eligible"]:
        session["eligible"] = True
        lead = t("eligible_ok", lang, service=service_name)

    # 3. The rest of the form.
    remaining = [k for k in FIELD_ORDER[cert] if k not in profile]
    if remaining:
        return _join(lead, _ask(session, remaining[0], lang, WorkflowStep.ELIGIBILITY_ASSESSED))
    session["awaiting_field"] = None

    # 4. Documents.
    checklist = agent._build_document_checklist(session["uploaded_documents"])
    session["validation_result"] = checklist.model_dump()
    if not checklist.is_complete:
        session["stage"] = STAGE_AWAITING_DOCUMENTS
        session["current_step"] = (
            WorkflowStep.DOCUMENTS_UPLOADED.value
            if session["uploaded_documents"]
            else WorkflowStep.DOCUMENTS_PENDING.value
        )
        items = "\n".join(
            f"• {item['document_name']}"
            for item in checklist.checklist
            if item["status"] == "MISSING"
        )
        return _join(lead, t("docs_prompt", lang, mb=settings.max_upload_mb, items=items))

    # 5. Everything is in: ready for the user's review and approval.
    session["stage"] = STAGE_READY_TO_SUBMIT
    session["current_step"] = WorkflowStep.AWAITING_APPROVAL.value
    return _join(lead, t("review_prompt", lang))


def _apply_opportunistic(session: dict, text: str) -> None:
    """Pick up details the user volunteered in the same message that named the certificate.

    Deliberately conservative: only Maharashtra is taken from free text (so "admission in
    Delhi University" can't be mistaken for where they live), and income only when the
    message talks about income.
    """
    profile = session["user_profile"]
    if parse_state(text) == "Maharashtra":
        profile["state"] = "Maharashtra"
    if session["certificate_type"] == CertificateType.NCL_CERT.value and re.search(
        r"income|earn|salary|उत्पन्न|आय|कमाई", text, re.IGNORECASE
    ):
        income = parse_income(text)
        if income is not None:
            profile["annual_family_income"] = income


async def process_message(
    session_id: str,
    user_id: str,
    user_message: str,
    language: str = "en",
) -> dict:
    """Handle one chat turn. Returns a dict matching the ChatResponse schema."""
    lang = normalize_lang(language)
    session = _SESSIONS.get(session_id) or _create_session(session_id, user_id, lang)
    session["language"] = lang
    text = user_message.strip()

    # Finished or dead-ended conversations don't continue.
    if session["stage"] == STAGE_SUBMITTED:
        ref = (session["submission"] or {}).get("external_application_id", "")
        return build_response(session, t("already_submitted", lang, ref=ref))
    if session["stage"] == STAGE_NOT_ELIGIBLE:
        return build_response(session, t("not_eligible_followup", lang))

    # Work out which certificate we're doing.
    newly_identified = False
    if not session["certificate_type"]:
        detected = detect_certificate_type(text)
        if detected != CertificateType.UNKNOWN:
            session["certificate_type"] = detected.value
            newly_identified = True
            logger.info("[%s] certificate: %s", session_id, detected.value)

    if not session["certificate_type"]:
        lead = await _llm_reply(session, text, lang, _TASK_GREET)
        reply = _join(lead, t("choose_certificate", lang))
        session["stage"] = STAGE_IDENTIFYING
        session["current_step"] = WorkflowStep.GREETING.value
        _remember(session, text, reply)
        return build_response(session, reply)

    agent = _CERT_AGENTS[session["certificate_type"]]
    lead = ""
    if newly_identified:
        _apply_opportunistic(session, text)
        rules = agent.rules
        lead = await _llm_reply(session, text, lang, _TASK_INTRO) or t(
            "intro_fallback",
            lang,
            service=rules["service_name"],
            officer=rules["designated_officer"],
            days=rules["time_limit_days"],
        )
    elif session["awaiting_field"]:
        key = session["awaiting_field"]
        if looks_like_question(text):
            # A side question, not an answer: reply to it, then ask again.
            lead = await _llm_reply(session, text, lang, _TASK_ANSWER)
        else:
            value = FIELD_SPECS[key].parse(text)
            if value is None:
                lead = t(f"hint_{key}", lang)  # couldn't understand: say so, ask again
            else:
                session["user_profile"][key] = value
                session["awaiting_field"] = None
                lead = t("ack", lang)
    else:
        lead = await _llm_reply(session, text, lang, _TASK_ANSWER)

    reply = _join(lead, _advance(session, lang))
    _remember(session, text, reply)
    return build_response(session, reply)


# ── Documents ─────────────────────────────────────────────────────────────────


def upload_block_reason(session: dict) -> Optional[str]:
    """Why a document can't be attached right now (a message for the user), or None."""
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
    """Map what the user picked to an official option for their certificate, or None.

    This is what stops arbitrary strings being stored as a "document type".
    """
    agent = _CERT_AGENTS.get(session.get("certificate_type"))
    if agent is None:
        return None
    wanted = _norm(requested)
    for group in agent.rules.get("required_documents", {}).values():
        for option in group.get("options", []):
            if _norm(option) == wanted:
                return option
    return None


def register_document(session: dict, doc: dict) -> dict:
    """Record an uploaded document in the session and move the conversation on."""
    lang = session["language"]
    session["uploaded_documents"].append(doc)
    received = t(
        "doc_received", lang, doc_type=_pretty_type(doc["document_type"]), filename=doc["filename"]
    )
    reply = _join(received, _advance(session, lang))
    _remember(session, None, reply)
    return build_response(session, reply)


def remove_document(session: dict, document_id: str) -> Optional[dict]:
    """Drop a document from the session. Returns None if it wasn't attached."""
    lang = session["language"]
    removed = next(
        (d for d in session["uploaded_documents"] if d["document_id"] == document_id), None
    )
    if removed is None:
        return None
    session["uploaded_documents"].remove(removed)
    reply = _join(
        t("doc_removed", lang, doc_type=_pretty_type(removed["document_type"])),
        _advance(session, lang),
    )
    _remember(session, None, reply)
    return build_response(session, reply)


# ── Submission ────────────────────────────────────────────────────────────────


def build_application_payload(session: dict) -> dict:
    """The complete application, as it will be handed to the government portal adapter."""
    cert = session["certificate_type"]
    agent = _CERT_AGENTS[cert]
    docs = session["uploaded_documents"]
    draft = agent._map_form_fields(_profile_model(session["user_profile"]), docs)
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
    """Take the submit lock. False if a submit for this session is already in flight."""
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


# ── Response ──────────────────────────────────────────────────────────────────


def _checklist_view(agent: Any, session: dict) -> list[dict]:
    result = agent._build_document_checklist(session["uploaded_documents"])
    groups = agent.rules.get("required_documents", {})
    items = []
    for item in result.checklist:
        group = groups.get(item["requirement_type"], {})
        if group.get("group") == "ALL_MANDATORY":
            options = [item["document_name"]]  # each mandatory document is its own row
        else:
            options = list(group.get("options", []))
        items.append({**item, "options": options})
    return items


def build_response(session: dict, reply: str) -> dict:
    """Everything the UI needs after any turn, as a ChatResponse-shaped dict."""
    cert = session["certificate_type"]
    lang = session["language"]
    agent = _CERT_AGENTS.get(cert)

    collected: list[dict] = []
    checklist: list[dict] = []
    if agent:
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
        checklist = _checklist_view(agent, session)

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
