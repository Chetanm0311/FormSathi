"""Conversational manager for FormSathi.

Replaces the one-shot LangGraph execution with a proper turn-based
conversation that:
  1. Maintains session state in memory (keyed by session_id)
  2. Uses Ollama/OpenAI to hold a natural conversation
  3. Collects user profile info before calling deterministic agents
  4. Calls cert agents only when enough data is gathered

State is stored in a process-level dict for the hackathon.
In production: persist to PostgreSQL session_state column.
"""

import json
import os
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.navigation_agent import detect_certificate_type
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import (
    CertificateType,
    UserProfile,
    WorkflowStep,
)
from app.core.llm import get_llm
from app.core.logging import logger

# ── In-memory session store (session_id → state dict) ────────────────────────
# Survives within a single server process. Good enough for a hackathon demo.
_SESSIONS: dict[str, dict] = {}

# ── Certificate agent registry ────────────────────────────────────────────────
_CERT_AGENTS = {
    CertificateType.INCOME_CERT.value: IncomeCertAgent(),
    CertificateType.CASTE_CERT.value: CasteCertAgent(),
    CertificateType.NCL_CERT.value: NonCreamlierAgent(),
}

_PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/"

# ── System prompt ─────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are FormSathi, an AI assistant that helps Indian citizens apply for Maharashtra \
government certificates via the Aaple Sarkar portal.

You help with three certificates:
1. Income Certificate (उत्पन्न प्रमाणपत्र) — 15 working days
2. Caste Certificate (जात प्रमाणपत्र) — 45 working days  
3. Non-Creamy Layer (NCL) Certificate — 21 working days

CONVERSATION RULES:
- Be warm, helpful and concise. Use the user's preferred language (English/Hindi/Marathi).
- Ask ONE question at a time to collect required information.
- NEVER make up eligibility rules. Use only the official rules provided in context.
- NEVER fabricate document names or government procedures.
- Always clarify you are a preparation assistant, NOT the government portal.

WHEN the user mentions a certificate:
1. Acknowledge it warmly and explain what it is in 1-2 sentences.
2. Ask for their state (to verify Maharashtra residency).
3. Ask for their district.
4. Based on certificate type, ask for additional info:
   - Income Cert: just state + district is enough to start
   - Caste Cert: also ask for caste category (SC/ST/OBC/VJNT/SBC) and caste name
   - NCL Cert: also ask if they have a caste certificate and their annual family income

5. Once you have enough info, summarize what you know and ask user to confirm.
6. Then tell them the official document checklist for their certificate.
7. Ask them to upload documents via the Document Center.
8. Once documents are uploaded, offer to generate the application draft.

CURRENT SESSION STATE (use this to avoid re-asking):
{session_context}

OFFICIAL CERTIFICATE RULES:
{rules_context}
"""


def _load_rules_context(cert_type: Optional[str]) -> str:
    """Load the relevant rules JSON as a readable string."""
    if not cert_type or cert_type == CertificateType.UNKNOWN.value:
        return "No certificate selected yet."
    rules_dir = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "rules")
    code_map = {
        CertificateType.INCOME_CERT.value: "income_rules.json",
        CertificateType.CASTE_CERT.value: "caste_rules.json",
        CertificateType.NCL_CERT.value: "ncl_rules.json",
    }
    fname = code_map.get(cert_type)
    if not fname:
        return "Rules not available."
    path = os.path.join(rules_dir, fname)
    try:
        with open(path) as f:
            rules = json.load(f)
        # Return a compact readable version
        lines = [
            f"Certificate: {rules['service_name']}",
            f"Processing time: {rules['time_limit_days']} days",
            f"Officer: {rules['designated_officer']}",
            "Required documents:",
        ]
        for group, data in rules.get("required_documents", {}).items():
            group_label = group.replace("_", " ").title()
            grouping = data.get("group", "ANY_ONE")
            options = data.get("options", [])
            if grouping == "ALL_MANDATORY":
                lines.append(f"  {group_label} (ALL required): {', '.join(options)}")
            else:
                lines.append(f"  {group_label} (any one): {', '.join(options[:5])}{'...' if len(options) > 5 else ''}")
        return "\n".join(lines)
    except Exception:
        return "Rules file unavailable."


def _build_session_context(session: dict) -> str:
    """Summarise current session state for the system prompt."""
    parts = []
    cert = session.get("certificate_type")
    if cert and cert != CertificateType.UNKNOWN.value:
        parts.append(f"Certificate requested: {cert.replace('_', ' ')}")
    step = session.get("current_step")
    if step:
        parts.append(f"Current step: {step}")
    profile = session.get("user_profile") or {}
    if profile:
        known = {k: v for k, v in profile.items() if v is not None and k != "extra_fields"}
        if known:
            parts.append(f"Known user info: {json.dumps(known, ensure_ascii=False)}")
    elig = session.get("eligibility_result")
    if elig:
        parts.append(f"Eligibility: {elig.get('outcome')} — {elig.get('explanation')}")
    docs = session.get("uploaded_documents", [])
    if docs:
        doc_types = [d.get("document_type") for d in docs]
        parts.append(f"Uploaded documents: {', '.join(doc_types)}")
    return "\n".join(parts) if parts else "Fresh conversation — no info collected yet."


def _extract_profile_updates(user_message: str, current_profile: dict) -> dict:
    """Very lightweight NLP to extract profile fields from user message.
    The LLM handles the conversation; this supplements with keyword extraction.
    """
    msg = user_message.lower()
    updates = {}

    # State detection
    if "maharashtra" in msg:
        updates["state"] = "Maharashtra"
    elif any(s in msg for s in ["gujarat", "karnataka", "delhi", "up ", "uttar pradesh"]):
        for state in ["Gujarat", "Karnataka", "Delhi", "Uttar Pradesh"]:
            if state.lower() in msg:
                updates["state"] = state
                break

    # District extraction (simple: look for "district" keyword)
    if "district" in msg:
        words = user_message.split()
        for i, w in enumerate(words):
            if w.lower() == "district" and i > 0:
                updates["district"] = words[i - 1].title()
                break

    # Income extraction
    for marker in ["lakh", "lac", "₹", "rs ", "inr", "income"]:
        if marker in msg:
            # Try to extract a number
            import re
            nums = re.findall(r"[\d,]+(?:\.\d+)?", user_message)
            if nums:
                val_str = nums[0].replace(",", "")
                try:
                    val = float(val_str)
                    # Normalize lakh
                    if "lakh" in msg or "lac" in msg:
                        val *= 100_000
                    if val > 0:
                        updates["annual_family_income"] = val
                except ValueError:
                    pass
            break

    # Caste certificate possession
    if any(p in msg for p in ["have caste", "has caste", "yes caste", "caste certificate available"]):
        updates["has_caste_certificate"] = True
    elif any(p in msg for p in ["no caste", "don't have caste", "dont have caste"]):
        updates["has_caste_certificate"] = False

    # Caste category
    for cat in ["sc", "st", "obc", "vjnt", "sbc", "nt"]:
        if f" {cat} " in f" {msg} " or msg.startswith(cat) or msg.endswith(cat):
            updates["caste_category"] = cat.upper()
            break

    return updates


async def process_message(
    session_id: str,
    user_id: str,
    user_message: str,
    language: str = "en",
) -> dict:
    """
    Main entry point for a chat turn.
    Returns a dict matching ChatResponse schema.
    """
    # ── Load or create session ────────────────────────────────────────────────
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = {
            "session_id": session_id,
            "user_id": user_id,
            "language": language,
            "messages": [],                    # list of {role, content}
            "certificate_type": None,
            "current_step": WorkflowStep.GREETING.value,
            "user_profile": {},
            "eligibility_result": None,
            "uploaded_documents": [],
            "validation_result": None,
            "application_draft": None,
            "pending_questions": [],
            "suggested_documents": [],
        }

    session = _SESSIONS[session_id]

    # ── Detect certificate type from this message ─────────────────────────────
    if not session["certificate_type"] or session["certificate_type"] == CertificateType.UNKNOWN.value:
        detected = detect_certificate_type(user_message)
        if detected != CertificateType.UNKNOWN:
            session["certificate_type"] = detected.value
            session["current_step"] = WorkflowStep.SERVICE_IDENTIFIED.value
            logger.info("[%s] Detected certificate type: %s", session_id, detected.value)

    # ── Extract any profile info the user mentioned ───────────────────────────
    profile_updates = _extract_profile_updates(user_message, session["user_profile"])
    if profile_updates:
        session["user_profile"].update(profile_updates)
        logger.info("[%s] Profile updated: %s", session_id, profile_updates)

    # ── Run deterministic eligibility check if we have enough info ────────────
    cert_type = session.get("certificate_type")
    elig_result = None
    if cert_type and cert_type in _CERT_AGENTS:
        profile = UserProfile(**{k: v for k, v in session["user_profile"].items()
                                  if k in UserProfile.model_fields})
        agent = _CERT_AGENTS[cert_type]
        elig_result = agent._evaluate_eligibility(profile)
        session["eligibility_result"] = elig_result.model_dump()
        if elig_result.outcome == "POTENTIALLY_ELIGIBLE":
            session["current_step"] = WorkflowStep.ELIGIBILITY_ASSESSED.value

    # ── Build the LLM prompt ──────────────────────────────────────────────────
    session_context = _build_session_context(session)
    rules_context = _load_rules_context(cert_type)

    system_prompt = _SYSTEM_PROMPT.format(
        session_context=session_context,
        rules_context=rules_context,
    )

    # Append eligibility result to context if it just ran
    if elig_result:
        elig_note = f"\n\n[ELIGIBILITY CHECK RESULT — just computed deterministically]\n"
        elig_note += f"Outcome: {elig_result.outcome}\n"
        elig_note += f"Explanation: {elig_result.explanation}\n"
        if elig_result.missing_information:
            elig_note += f"Still need: {', '.join(elig_result.missing_information)}\n"
        if elig_result.outcome == "POTENTIALLY_ELIGIBLE":
            elig_note += "→ You can now tell the user they are eligible and present the document checklist.\n"
        elif elig_result.outcome == "INSUFFICIENT_INFO":
            elig_note += "→ Ask the user for the missing information listed above.\n"
        system_prompt += elig_note

    # Build langchain messages
    lc_messages = [SystemMessage(content=system_prompt)]
    for m in session["messages"]:
        if m["role"] == "user":
            lc_messages.append(HumanMessage(content=m["content"]))
        else:
            lc_messages.append(AIMessage(content=m["content"]))
    lc_messages.append(HumanMessage(content=user_message))

    # ── Call LLM ──────────────────────────────────────────────────────────────
    llm = get_llm(temperature=0.3)
    response = await llm.ainvoke(lc_messages)
    ai_reply = response.content.strip()

    # ── Persist messages to session ───────────────────────────────────────────
    session["messages"].append({"role": "user", "content": user_message})
    session["messages"].append({"role": "assistant", "content": ai_reply})

    # Keep last 20 messages to avoid context overflow
    if len(session["messages"]) > 20:
        session["messages"] = session["messages"][-20:]

    # ── Derive pending questions from eligibility ─────────────────────────────
    pending = []
    if elig_result and elig_result.missing_information:
        pending = elig_result.missing_information

    # ── Suggest documents once eligibility is confirmed ───────────────────────
    suggested_docs: list[str] = []
    if (cert_type and cert_type in _CERT_AGENTS
            and session.get("current_step") == WorkflowStep.ELIGIBILITY_ASSESSED.value):
        agent = _CERT_AGENTS[cert_type]
        empty_checklist = agent._build_document_checklist([])
        suggested_docs = [
            item["document_name"]
            for item in empty_checklist.checklist
            if item["status"] == "MISSING"
        ]
        session["suggested_documents"] = suggested_docs

    logger.info(
        "[%s] step=%s cert=%s reply_len=%d",
        session_id,
        session["current_step"],
        cert_type,
        len(ai_reply),
    )

    return {
        "reply": ai_reply,
        "session_id": session_id,
        "application_id": session.get("application_id"),
        "certificate_type": cert_type,
        "current_step": session["current_step"],
        "pending_questions": pending,
        "suggested_documents": suggested_docs,
    }


def get_session(session_id: str) -> Optional[dict]:
    return _SESSIONS.get(session_id)


def clear_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)
