"""Admin review checks: every finding and the recommendation come from here.

Given a submitted application, run_checks() re-verifies everything from the stored data:
required documents against the official rules, eligibility re-evaluated from what was
submitted (never trusting the earlier chat), form completeness, whether the applicant's name
appears in each document's OCR text, document readability, and duplicate applications.
decide() turns the findings into APPROVE / REJECT / NEEDS_ATTENTION.

All pure functions, so they are tested without a database or an LLM. The admin review agent
(app/agents/admin_review_agent) only words the result; it cannot change it, and the admin
always makes the final decision.
"""

import re
from typing import Optional

from pydantic import BaseModel

from app.validation.checklist import build_document_checklist
from app.validation.eligibility import evaluate_eligibility
from app.validation.form_mapping import map_form_fields
from app.validation.models import UserProfile

PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"
APPROVE, REJECT, NEEDS_ATTENTION = "APPROVE", "REJECT", "NEEDS_ATTENTION"

# Below this average OCR confidence the document text can't be trusted.
LOW_OCR_CONFIDENCE = 0.6


class Finding(BaseModel):
    check: str
    status: str  # PASS | WARN | FAIL | INFO
    detail: str


def profile_from_fields(fields: dict) -> UserProfile:
    """Rebuild a UserProfile from a stored application.

    The application stores the applicant's name as `applicant_name` (the form field), while
    UserProfile calls it `name`. Without this mapping the name would be dropped and every
    application would be reported as having incomplete details.
    """
    allowed = UserProfile.model_fields
    data = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if data.get("name") is None and fields.get("applicant_name"):
        data["name"] = fields["applicant_name"]
    return UserProfile(**data)


def name_match(name: str, text: str) -> Optional[str]:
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
) -> list[Finding]:
    """All findings for one application.

    documents:          [{document_type, filename, is_deleted, extracted_data, extraction_confidence}]
    other_applications: [{status}] — the same applicant's other applications for this service
    """
    findings: list[Finding] = []
    live_docs = [d for d in documents if not d.get("is_deleted")]

    # 1. Required documents, straight from the official checklist rules.
    for item in build_document_checklist(service_code, live_docs).checklist:
        ok = item["status"] == "AVAILABLE"
        findings.append(
            Finding(
                check=f"Document: {item['document_name']}",
                status=PASS if ok else FAIL,
                detail="Provided" if ok else "Required document is missing",
            )
        )

    # 2. The form is complete.
    profile = profile_from_fields(form_fields)
    draft = map_form_fields(service_code, profile, live_docs)
    findings.append(
        Finding(
            check="Application details complete",
            status=PASS if not draft.missing_fields else FAIL,
            detail="All required fields filled"
            if not draft.missing_fields
            else "Missing: " + ", ".join(draft.missing_fields),
        )
    )

    # 3. Eligibility, re-evaluated from what was submitted (never trusting the earlier chat).
    for cond in evaluate_eligibility(service_code, profile).conditions:
        findings.append(
            Finding(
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
                Finding(check=f"File: {label}", status=FAIL, detail="The applicant deleted this file after submitting")
            )
            continue

        extracted = d.get("extracted_data") or {}
        text = str(extracted.get("full_text") or "").strip()
        confidence = d.get("extraction_confidence")
        if not text:
            findings.append(
                Finding(
                    check=f"Readable: {label}",
                    status=INFO,
                    detail="No text could be read automatically — please check this document by eye",
                )
            )
            continue

        if confidence is not None and confidence < LOW_OCR_CONFIDENCE:
            findings.append(
                Finding(
                    check=f"Readable: {label}",
                    status=WARN,
                    detail=f"Low reading confidence ({confidence:.0%}) — please check this document by eye",
                )
            )
        else:
            findings.append(Finding(check=f"Readable: {label}", status=PASS, detail="Text read successfully"))

        match = name_match(name, text) if name else None
        if match == "full":
            findings.append(
                Finding(check=f"Name on: {label}", status=PASS, detail="Applicant's name found in the document")
            )
        elif match == "partial":
            findings.append(
                Finding(check=f"Name on: {label}", status=WARN, detail="Only part of the applicant's name was found")
            )
        elif match == "none":
            findings.append(
                Finding(
                    check=f"Name on: {label}",
                    status=WARN,
                    detail="Applicant's name was not found in the document text (it may be a different spelling or script)",
                )
            )

    # 5. Duplicates.
    for other in other_applications:
        if other.get("status") in ("SUBMISSION_SIMULATED", "UNDER_REVIEW", "APPROVED"):
            findings.append(
                Finding(
                    check="Duplicate application",
                    status=WARN,
                    detail=f"The applicant has another application for this certificate "
                    f"({other['status'].replace('_', ' ').lower()})",
                )
            )
            break

    return findings


def decide(findings: list) -> str:
    """Recommendation: any FAIL → reject; any WARN → look closer; otherwise approve."""
    statuses = {f.status for f in findings}
    if FAIL in statuses:
        return REJECT
    if WARN in statuses:
        return NEEDS_ATTENTION
    return APPROVE


def scripted_summary(findings: list, recommendation: str) -> str:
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


def suggested_note(findings: list, recommendation: str) -> str:
    """A starting point for the admin's decision note (they can edit it)."""
    if recommendation == APPROVE:
        return "Required documents are present and the details are consistent with them."
    failed = [f.detail for f in findings if f.status == FAIL]
    if recommendation == REJECT and failed:
        return "Not approved: " + "; ".join(failed) + "."
    flagged = [f.check for f in findings if f.status == WARN]
    return ("Checked manually: " + "; ".join(flagged) + ".") if flagged else ""
