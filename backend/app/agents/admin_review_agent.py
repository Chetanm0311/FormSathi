"""Admin review agent — helps an admin validate a submitted application.

It produces an ADVISORY report: a list of findings, a recommendation and a short summary.
The admin always makes the decision; nothing here approves or rejects anything.

Division of labour (same principle as the citizen chat):
  * Deterministic code produces every finding and the recommendation: required documents
    against the official rules, eligibility re-evaluated from the submitted data, form
    completeness, whether the applicant's name appears in each document's OCR text,
    document readability, and duplicate applications.
  * The LLM only turns the finished findings into a short plain-language summary. It is
    shown the check names and PASS/WARN/FAIL results only — never names, addresses,
    amounts or document text — and if it is unavailable the scripted summary is used.

`run_checks` / `decide` are pure functions so they can be tested without a database or LLM.
"""

import asyncio
import re
from datetime import datetime, timezone
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import UserProfile
from app.core.logging import logger
from app.schemas.admin import AiFinding, AiReview

PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"
APPROVE, REJECT, NEEDS_ATTENTION = "APPROVE", "REJECT", "NEEDS_ATTENTION"

_AGENTS = {
    "INCOME_CERT": IncomeCertAgent(),
    "CASTE_CERT": CasteCertAgent(),
    "NCL_CERT": NonCreamlierAgent(),
}

# Below this average OCR confidence the document text can't be trusted.
_LOW_OCR_CONFIDENCE = 0.6
_LLM_TIMEOUT_SECONDS = 20
_MAX_SUMMARY_CHARS = 600


def _profile_from_fields(fields: dict) -> UserProfile:
    """Rebuild a UserProfile from a stored application.

    The certificate agents save the applicant's name as `applicant_name` (the form field),
    while UserProfile calls it `name`. Without this mapping the name would be dropped and
    every application would be reported as having incomplete details.
    """
    allowed = UserProfile.model_fields
    data = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if data.get("name") is None and fields.get("applicant_name"):
        data["name"] = fields["applicant_name"]
    return UserProfile(**data)


def _name_match(name: str, text: str) -> Optional[str]:
    """How well the applicant's name appears in a document's text: 'full' | 'partial' | 'none'."""
    tokens = [t for t in re.split(r"[^\w]+", name.lower()) if len(t) >= 2]
    if not tokens:
        return None
    haystack = text.lower()
    hits = sum(1 for t in tokens if t in haystack)
    if hits == len(tokens):
        return "full"
    return "partial" if hits / len(tokens) >= 0.5 else "none"


def run_checks(
    service_code: str,
    form_fields: dict,
    documents: list[dict],
    other_applications: list[dict],
) -> list[AiFinding]:
    """All findings for one application.

    documents:          [{document_type, filename, is_deleted, extracted_data, extraction_confidence}]
    other_applications: [{status}] — the same applicant's other applications for this service
    """
    agent = _AGENTS[service_code]
    findings: list[AiFinding] = []
    live_docs = [d for d in documents if not d.get("is_deleted")]

    # 1. Required documents, straight from the official checklist rules.
    checklist = agent._build_document_checklist(live_docs)
    for item in checklist.checklist:
        ok = item["status"] == "AVAILABLE"
        findings.append(
            AiFinding(
                check=f"Document: {item['document_name']}",
                status=PASS if ok else FAIL,
                detail="Provided" if ok else "Required document is missing",
            )
        )

    # 2. The form is complete.
    profile = _profile_from_fields(form_fields)
    draft = agent._map_form_fields(profile, live_docs)
    findings.append(
        AiFinding(
            check="Application details complete",
            status=PASS if not draft.missing_fields else FAIL,
            detail="All required fields filled"
            if not draft.missing_fields
            else "Missing: " + ", ".join(draft.missing_fields),
        )
    )

    # 3. Eligibility, re-evaluated from what was submitted (never trusting the earlier chat).
    eligibility = agent._evaluate_eligibility(profile)
    for cond in eligibility.conditions:
        findings.append(
            AiFinding(
                check=f"Eligibility: {cond.condition}",
                status=PASS if cond.satisfied else FAIL,
                detail=cond.explanation,
            )
        )

    # 4. Each document: still on file, readable, and about the right person.
    name = str(form_fields.get("applicant_name") or "")
    for d in documents:
        label = f"{d.get('document_type', 'Document')}"
        if d.get("is_deleted"):
            findings.append(
                AiFinding(check=f"File: {label}", status=FAIL, detail="The applicant deleted this file after submitting")
            )
            continue

        extracted = d.get("extracted_data") or {}
        text = str(extracted.get("full_text") or "").strip()
        confidence = d.get("extraction_confidence")
        if not text:
            findings.append(
                AiFinding(
                    check=f"Readable: {label}",
                    status=INFO,
                    detail="No text could be read automatically — please check this document by eye",
                )
            )
            continue

        if confidence is not None and confidence < _LOW_OCR_CONFIDENCE:
            findings.append(
                AiFinding(
                    check=f"Readable: {label}",
                    status=WARN,
                    detail=f"Low reading confidence ({confidence:.0%}) — please check this document by eye",
                )
            )
        else:
            findings.append(AiFinding(check=f"Readable: {label}", status=PASS, detail="Text read successfully"))

        match = _name_match(name, text) if name else None
        if match == "full":
            findings.append(
                AiFinding(check=f"Name on: {label}", status=PASS, detail="Applicant's name found in the document")
            )
        elif match == "partial":
            findings.append(
                AiFinding(check=f"Name on: {label}", status=WARN, detail="Only part of the applicant's name was found")
            )
        elif match == "none":
            findings.append(
                AiFinding(
                    check=f"Name on: {label}",
                    status=WARN,
                    detail="Applicant's name was not found in the document text (it may be a different spelling or script)",
                )
            )

    # 5. Duplicates.
    for other in other_applications:
        if other.get("status") in ("SUBMISSION_SIMULATED", "UNDER_REVIEW", "APPROVED"):
            findings.append(
                AiFinding(
                    check="Duplicate application",
                    status=WARN,
                    detail=f"The applicant has another application for this certificate "
                    f"({other['status'].replace('_', ' ').lower()})",
                )
            )
            break

    return findings


def decide(findings: list[AiFinding]) -> str:
    """Recommendation: any FAIL → reject; any WARN → look closer; otherwise approve."""
    statuses = {f.status for f in findings}
    if FAIL in statuses:
        return REJECT
    if WARN in statuses:
        return NEEDS_ATTENTION
    return APPROVE


def scripted_summary(findings: list[AiFinding], recommendation: str) -> str:
    counts = {s: sum(1 for f in findings if f.status == s) for s in (PASS, WARN, FAIL, INFO)}
    tail = {
        APPROVE: "Nothing blocks approval.",
        REJECT: "Some checks failed, so rejection is recommended unless you can resolve them.",
        NEEDS_ATTENTION: "A few points need your judgement before deciding.",
    }[recommendation]
    parts = [f"{counts[PASS]} checks passed"]
    if counts[WARN]:
        parts.append(f"{counts[WARN]} need attention")
    if counts[FAIL]:
        parts.append(f"{counts[FAIL]} failed")
    if counts[INFO]:
        parts.append(f"{counts[INFO]} could not be checked automatically")
    return ", ".join(parts) + ". " + tail


def suggested_note(findings: list[AiFinding], recommendation: str) -> str:
    """A starting point for the admin's decision note (they can edit it)."""
    if recommendation == APPROVE:
        return "Required documents are present and the details are consistent with them."
    failed = [f.detail for f in findings if f.status == FAIL]
    if recommendation == REJECT and failed:
        return "Not approved: " + "; ".join(failed) + "."
    flagged = [f.check for f in findings if f.status == WARN]
    return ("Checked manually: " + "; ".join(flagged) + ".") if flagged else ""


_LLM_SYSTEM = """\
You assist a government officer who is reviewing a certificate application. Below are the \
results of automated checks. Write 2-3 plain sentences summarising them for the officer.

RULES:
- Do not make or announce the decision; the officer decides. You may mention the automated \
recommendation.
- Mention only what is in the results. Do not invent facts, names, numbers or reasons.
- Do not repeat the list; give the overall picture and what deserves a closer look.
"""


async def _llm_summary(findings: list[AiFinding], recommendation: str) -> str:
    """A friendlier summary from the LLM. '' if it is unavailable. Sees only check names and results."""
    try:
        from app.core.llm import get_llm  # imported lazily so tests need no LLM stack

        lines = "\n".join(f"{f.status} - {f.check}" for f in findings)
        messages = [
            SystemMessage(content=_LLM_SYSTEM),
            HumanMessage(content=f"Automated recommendation: {recommendation}\n\nCheck results:\n{lines}"),
        ]
        response = await asyncio.wait_for(get_llm(temperature=0.2).ainvoke(messages), timeout=_LLM_TIMEOUT_SECONDS)
        text = str(response.content).strip()
        return text[:_MAX_SUMMARY_CHARS].rsplit(" ", 1)[0] + "…" if len(text) > _MAX_SUMMARY_CHARS else text
    except Exception as exc:
        logger.warning("Admin agent: LLM unavailable (%s); using scripted summary", exc)
        return ""


async def review(
    service_code: str,
    form_fields: dict,
    documents: list[dict],
    other_applications: list[dict],
    *,
    use_llm: bool = True,
) -> AiReview:
    """Run every check and assemble the report."""
    findings = run_checks(service_code, form_fields, documents, other_applications)
    recommendation = decide(findings)

    summary = await _llm_summary(findings, recommendation) if use_llm else ""
    return AiReview(
        recommendation=recommendation,
        summary=summary or scripted_summary(findings, recommendation),
        suggested_note=suggested_note(findings, recommendation),
        findings=findings,
        generated_at=datetime.now(timezone.utc),
        used_llm=bool(summary),
    )

