"""Unit tests for the admin review checks (app.validation.admin_checks): pure functions,
no DB and no LLM."""

from app.validation.admin_checks import (
    APPROVE,
    NEEDS_ATTENTION,
    REJECT,
    decide,
    run_checks,
)
from app.validation.admin_checks import name_match as _name_match
from app.validation.admin_checks import profile_from_fields as _profile_from_fields

# What a finished chat actually stores: the form field is `applicant_name`, not `name`.
INCOME_FIELDS = {
    "applicant_name": "Ramesh Patil",
    "state": "Maharashtra",
    "district": "Pune",
    "address": "12 MG Road, Kothrud, Pune",
    "certificate_purpose": "Income Certificate",
    "applicant_email": "ramesh@example.com",
}

# One document from each required group (identity, address, income).
INCOME_DOCS = [
    {"document_type": "AADHAAR CARD", "filename": "a.pdf", "is_deleted": False},
    {"document_type": "RATION CARD", "filename": "r.pdf", "is_deleted": False},
    {"document_type": "INCOME TAX STATEMENT LETTER", "filename": "i.pdf", "is_deleted": False},
]


def _status(findings, check_prefix):
    return [f.status for f in findings if f.check.startswith(check_prefix)]


class TestProfileFromFields:
    def test_applicant_name_becomes_profile_name(self):
        """Regression: the name was dropped, so every application looked incomplete."""
        profile = _profile_from_fields(INCOME_FIELDS)
        assert profile.name == "Ramesh Patil"

    def test_explicit_name_is_kept(self):
        profile = _profile_from_fields({"name": "Sita", "applicant_name": "Someone Else"})
        assert profile.name == "Sita"

    def test_unknown_keys_are_ignored(self):
        profile = _profile_from_fields({"applicant_email": "x@y.z", "documents": [], "state": "Goa"})
        assert profile.state == "Goa"


class TestRunChecks:
    def test_complete_income_application_has_no_failures(self):
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, INCOME_DOCS, [])
        assert "FAIL" not in {f.status for f in findings}
        assert _status(findings, "Application details complete") == ["PASS"]
        assert decide(findings) in (APPROVE, NEEDS_ATTENTION)  # unreadable docs only add INFO

    def test_missing_document_fails(self):
        docs = [d for d in INCOME_DOCS if d["document_type"] != "INCOME TAX STATEMENT LETTER"]
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, docs, [])
        assert "FAIL" in _status(findings, "Document: Proof of Income")
        assert decide(findings) == REJECT

    def test_missing_name_fails_completeness(self):
        fields = {k: v for k, v in INCOME_FIELDS.items() if k != "applicant_name"}
        findings = run_checks("INCOME_CERT", fields, INCOME_DOCS, [])
        assert _status(findings, "Application details complete") == ["FAIL"]

    def test_non_maharashtra_applicant_fails_eligibility(self):
        findings = run_checks("INCOME_CERT", {**INCOME_FIELDS, "state": "Gujarat"}, INCOME_DOCS, [])
        assert "FAIL" in _status(findings, "Eligibility: Resident of Maharashtra")
        assert decide(findings) == REJECT

    def test_deleted_document_is_flagged_and_not_counted(self):
        docs = [dict(d) for d in INCOME_DOCS]
        docs[0]["is_deleted"] = True  # the identity document
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, docs, [])
        assert "FAIL" in _status(findings, "File: ")
        assert "FAIL" in _status(findings, "Document: Proof of Identity")

    def test_duplicate_application_warns(self):
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, INCOME_DOCS, [{"status": "APPROVED"}])
        assert "WARN" in _status(findings, "Duplicate application")

    def test_name_not_in_document_text_warns(self):
        docs = [dict(d) for d in INCOME_DOCS]
        docs[0]["extracted_data"] = {"full_text": "GOVERNMENT OF INDIA Suresh Kale"}
        docs[0]["extraction_confidence"] = 0.95
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, docs, [])
        assert "WARN" in _status(findings, "Name on: ")
        assert decide(findings) == NEEDS_ATTENTION

    def test_name_in_document_text_passes(self):
        docs = [dict(d) for d in INCOME_DOCS]
        docs[0]["extracted_data"] = {"full_text": "Name: RAMESH PATIL  DOB 01/01/1990"}
        docs[0]["extraction_confidence"] = 0.95
        findings = run_checks("INCOME_CERT", INCOME_FIELDS, docs, [])
        assert _status(findings, "Name on: ") == ["PASS"]

    def test_ncl_over_income_ceiling_fails(self):
        fields = {
            "applicant_name": "Ramesh Patil",
            "state": "Maharashtra",
            "district": "Pune",
            "address": "12 MG Road, Kothrud, Pune",
            "caste_category": "OBC",
            "caste_name": "Kunbi",
            "annual_family_income": 1_200_000,
            "has_caste_certificate": True,
        }
        findings = run_checks("NCL_CERT", fields, [], [])
        assert any(f.status == "FAIL" and "income" in f.check.lower() for f in findings)


class TestDecide:
    def test_fail_beats_warn(self):
        from app.schemas.admin import AiFinding

        findings = [
            AiFinding(check="a", status="WARN", detail=""),
            AiFinding(check="b", status="FAIL", detail=""),
        ]
        assert decide(findings) == REJECT

    def test_only_pass_and_info_approves(self):
        from app.schemas.admin import AiFinding

        findings = [
            AiFinding(check="a", status="PASS", detail=""),
            AiFinding(check="b", status="INFO", detail=""),
        ]
        assert decide(findings) == APPROVE


class TestNameMatch:
    def test_full_partial_none(self):
        assert _name_match("Ramesh Patil", "ramesh patil resident") == "full"
        assert _name_match("Ramesh Kumar Patil", "ramesh patil") == "partial"
        assert _name_match("Ramesh Patil", "only ramesh here") == "partial"
        assert _name_match("Ramesh Patil", "nothing relevant") == "none"

    def test_empty_name_returns_none(self):
        assert _name_match("", "text") is None
