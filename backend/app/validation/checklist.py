"""Document checklist: which required documents has the applicant provided?

The requirements come from `required_documents` in the service's rules JSON. A group is
either ANY_ONE (one document from the list is enough) or ALL_MANDATORY (every listed
document is needed, and each gets its own row). A group may carry a `label` for the row.

Matching is deliberately forgiving about spelling of the document type
("AADHAAR_CARD" and "Aadhaar Card" are the same), and a type counts as a match if one name
contains the other. Pure function: no I/O.
"""

from typing import Iterable

from app.validation.models import ValidationResult
from app.validation.rules import load_rules

ANY_ONE_NOTE = "Any one of the listed documents is acceptable"
MANDATORY_NOTE = "Mandatory document"


def normalize_document_type(name: str) -> str:
    return (name or "").upper().strip().replace("_", " ")


def _matches(options: Iterable[str], uploaded: set[str]) -> bool:
    return any(opt in got or got in opt for opt in options for got in uploaded)


def build_document_checklist(service_code: str, docs: list[dict]) -> ValidationResult:
    """Compare the uploaded documents against the official requirements of a service."""
    rules = load_rules(service_code)
    uploaded = {
        n for n in (normalize_document_type(d.get("document_type") or "") for d in docs) if n
    }

    checklist: list[dict] = []
    for group_key, group in rules["required_documents"].items():
        options = [normalize_document_type(o) for o in group.get("options", [])]
        if group.get("group") == "ALL_MANDATORY":
            for option in options:
                checklist.append(
                    {
                        "requirement_type": group_key,
                        "document_name": option.title(),
                        "status": "AVAILABLE" if _matches([option], uploaded) else "MISSING",
                        "notes": MANDATORY_NOTE,
                    }
                )
        else:
            label = group.get("label") or group_key.replace("_", " ").title() + " (any one)"
            checklist.append(
                {
                    "requirement_type": group_key,
                    "document_name": label,
                    "status": "AVAILABLE" if _matches(options, uploaded) else "MISSING",
                    "notes": ANY_ONE_NOTE,
                }
            )

    missing = sum(1 for item in checklist if item["status"] == "MISSING")
    needs_review = sum(1 for item in checklist if item["status"] == "NEEDS_REVIEW")
    return ValidationResult(
        is_complete=(missing == 0),
        checklist=checklist,
        missing_count=missing,
        needs_review_count=needs_review,
    )
