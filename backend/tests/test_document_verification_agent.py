"""Tests for the document verification agent's decision logic (no OCR, no DB, no LLM)."""

import pytest

from app.agents.document_verification_agent import _MESSAGES, verdict_message
from app.validation.identity import (
    MISMATCH,
    NEEDS_REVIEW,
    VERIFIED,
    check_document_type,
    is_identity_document,
    match_name,
    verify_document,
)

APPLICANT = "Ramesh Kumar Patil"

AADHAAR_OWN = (
    "Government of India Ramesh Kumar Patil DOB 01/01/1990 Male "
    "1234 5678 9012 Unique Identification Authority of India"
)
AADHAAR_OTHER = (
    "Government of India Suresh Anand Kale DOB 05/05/1985 Male "
    "9876 5432 1098 Unique Identification Authority of India"
)


class TestMatchName:
    def test_full_name_present(self):
        assert match_name(APPLICANT, AADHAAR_OWN) == "full"

    def test_middle_name_missing_on_document_still_matches(self):
        assert match_name(APPLICANT, "Government of India Ramesh Patil Male") == "full"

    def test_only_surname_is_partial(self):
        assert match_name(APPLICANT, "Government of India Sunil Patil Male") == "partial"

    def test_someone_else_is_none(self):
        assert match_name(APPLICANT, AADHAAR_OTHER) == "none"

    def test_ocr_slip_in_a_name_is_tolerated(self):
        assert match_name(APPLICANT, "Government of India Ramsh Kumar Patil Male") == "full"

    def test_similar_but_different_surname_is_not_matched(self):
        assert match_name("Ramesh Patil", "Ramesh Patel") == "partial"

    def test_titles_are_ignored(self):
        assert match_name("Shri Ramesh Patil", "Ramesh Patil") == "full"

    def test_single_name(self):
        assert match_name("Ramesh", "Name Ramesh") == "full"
        assert match_name("Ramesh", "Name Suresh") == "none"

    def test_case_and_punctuation_do_not_matter(self):
        assert match_name(APPLICANT, "RAMESH, KUMAR; PATIL.") == "full"

    @pytest.mark.parametrize("name", ["", None, "रमेश पाटील"])
    def test_uncomparable_names_are_unknown(self, name):
        assert match_name(name, AADHAAR_OWN) == "unknown"


class TestDocumentType:
    def test_aadhaar_by_number_pattern(self):
        assert check_document_type("Aadhaar Card", "name 1234 5678 9012") is True

    def test_pan_text_is_not_an_aadhaar(self):
        assert check_document_type("Aadhaar Card", "Income Tax Department Permanent Account Number") is False

    def test_unknown_type_is_none(self):
        assert check_document_type("Income tax statement letter", "anything") is None

    def test_identity_document_detection(self):
        assert is_identity_document("Aadhaar Card")
        assert is_identity_document("PAN Card")
        assert is_identity_document("Driver's License")
        assert not is_identity_document("Electricity Bill")
        assert not is_identity_document("Ration Card")


class TestVerifyDocument:
    def test_own_document_is_verified(self):
        v = verify_document("Aadhaar Card", AADHAAR_OWN, 0.95, APPLICANT)
        assert (v.status, v.reason, v.name_match, v.type_match) == (VERIFIED, "ok", "full", True)

    def test_someone_elses_id_is_a_mismatch(self):
        v = verify_document("Aadhaar Card", AADHAAR_OTHER, 0.95, APPLICANT)
        assert v.status == MISMATCH
        assert v.reason == "name_mismatch"

    def test_blurry_scan_of_someone_elses_id_is_not_rejected(self):
        """Low OCR confidence must never be enough to reject a document."""
        v = verify_document("Aadhaar Card", AADHAAR_OTHER, 0.6, APPLICANT)
        assert v.status == NEEDS_REVIEW
        assert v.reason == "name_unclear"

    def test_address_proof_in_another_name_is_not_rejected(self):
        text = "Electricity bill consumer name Suresh Kale units 230 kWh amount due payable by"
        v = verify_document("Electricity Bill", text, 0.95, APPLICANT)
        assert v.status == NEEDS_REVIEW
        assert v.reason == "name_unclear"

    def test_partial_name_on_id_needs_review(self):
        text = "Government of India Sunil Patil Male 1234 5678 9012 Unique Identification Authority"
        v = verify_document("Aadhaar Card", text, 0.95, APPLICANT)
        assert v.status == NEEDS_REVIEW
        assert v.name_match == "partial"

    def test_wrong_document_type_needs_review(self):
        v = verify_document("PAN Card", AADHAAR_OWN, 0.95, APPLICANT)
        assert v.status == NEEDS_REVIEW
        assert v.reason == "wrong_type"
        assert v.type_match is False

    @pytest.mark.parametrize(
        "text,confidence",
        [("", 0.0), (None, 0.9), ("Ramesh Patil", 0.95), (AADHAAR_OWN, 0.2)],
    )
    def test_unreadable_documents_need_review(self, text, confidence):
        v = verify_document("Aadhaar Card", text, confidence, APPLICANT)
        assert v.status == NEEDS_REVIEW
        assert v.reason == "unreadable"

    def test_uncomparable_name_never_rejects(self):
        v = verify_document("Aadhaar Card", AADHAAR_OTHER, 0.95, "रमेश पाटील")
        assert v.status == NEEDS_REVIEW


class TestMessages:
    @pytest.mark.parametrize("lang", ["en", "hi", "mr"])
    def test_every_outcome_has_a_message_in_every_language(self, lang):
        assert set(_MESSAGES[lang]) == set(_MESSAGES["en"])

    def test_messages_fill_in_name_and_document(self):
        v = verify_document("Aadhaar Card", AADHAAR_OTHER, 0.95, APPLICANT)
        for lang in ("en", "hi", "mr"):
            msg = verdict_message(v, lang, "AADHAAR CARD", APPLICANT)
            assert APPLICANT in msg
            assert "{" not in msg and "}" not in msg

    def test_document_name_is_tidied(self):
        v = verify_document("Driver's License", AADHAAR_OWN, 0.95, APPLICANT)
        assert "Driver's License" in verdict_message(v, "en", "DRIVER'S LICENSE", APPLICANT)

    def test_unknown_language_falls_back_to_english(self):
        v = verify_document("Aadhaar Card", AADHAAR_OWN, 0.95, APPLICANT)
        assert verdict_message(v, "fr", "Aadhaar Card", APPLICANT).startswith("✅ I read")
