"""Application draft: map the applicant's profile and documents onto the form's fields.

Nothing is invented: a field the applicant has not given stays None and is reported in
`missing_fields`, and the draft is only `ready_for_approval` when nothing is missing.
The one default is the state, which is always Maharashtra for these services.
Pure function: no I/O.
"""

from app.validation.models import ApplicationDraft, UserProfile
from app.validation.rules import load_rules, normalize_service_code

# (form field, UserProfile attribute) — in the order the fields appear on the draft.
_BASE_FIELDS = (
    ("applicant_name", "name"),
    ("state", "state"),
    ("district", "district"),
    ("address", "address"),
)
_CASTE_FIELDS = (
    ("caste_category", "caste_category"),
    ("caste_name", "caste_name"),
)

_FIELDS = {
    "INCOME_CERT": _BASE_FIELDS,
    "CASTE_CERT": _BASE_FIELDS + _CASTE_FIELDS,
    "NCL_CERT": _BASE_FIELDS
    + _CASTE_FIELDS
    + (
        ("annual_family_income", "annual_family_income"),
        ("has_caste_certificate", "has_caste_certificate"),
    ),
}


def map_form_fields(service_code: str, profile: UserProfile, docs: list[dict]) -> ApplicationDraft:
    code = normalize_service_code(service_code)
    rules = load_rules(code)  # raises UnknownServiceError for an unsupported service
    values = profile.model_dump()

    fields: dict = {form_key: values.get(attr) for form_key, attr in _FIELDS[code]}
    fields["state"] = profile.state or "Maharashtra"
    if code == "INCOME_CERT":
        fields["certificate_purpose"] = rules["service_name"]

    missing = [key for key, value in fields.items() if value is None]

    for doc in docs:
        if doc.get("extracted_data"):
            fields.setdefault("extracted_from_documents", {})
            fields["extracted_from_documents"][doc["document_type"]] = doc["extracted_data"]

    return ApplicationDraft(
        form_fields=fields,
        missing_fields=missing,
        ready_for_approval=(len(missing) == 0),
    )
