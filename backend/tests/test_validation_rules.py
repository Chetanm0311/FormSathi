"""Checks on the rules data itself, plus the form mapping and service detection built on it.

If someone edits a rules JSON file and gets it wrong (a missing message, an operator the
engine doesn't know), these fail with a clear message instead of a crash in front of a citizen.
"""

import pytest

from app.validation.eligibility import SUPPORTED_OPERATORS
from app.validation.form_mapping import map_form_fields
from app.validation.models import UserProfile
from app.validation.rules import SERVICE_CODES, UnknownServiceError, load_rules

RULE_KEYS = {
    "rule_id", "description", "field", "operator", "label",
    "missing_label", "missing_message", "pass_message",
}


@pytest.mark.parametrize("code", SERVICE_CODES)
class TestRulesFiles:
    def test_service_code_matches_the_file(self, code):
        assert load_rules(code)["service_code"] == code

    def test_every_eligibility_rule_is_complete(self, code):
        for rule in load_rules(code)["eligibility_rules"]:
            assert RULE_KEYS <= set(rule), f"{rule.get('rule_id')} is missing keys"
            assert rule["operator"] in SUPPORTED_OPERATORS
            assert rule["field"] in UserProfile.model_fields

    def test_rule_messages_can_be_filled_in(self, code):
        for rule in load_rules(code)["eligibility_rules"]:
            numeric = rule["operator"] == "less_than_or_equal"
            context = {"actual": 1.0 if numeric else "x", "limit": rule.get("value")}
            for key in ("label", "pass_message", "fail_message"):
                if key in rule:
                    rule[key].format(**context)  # raises KeyError/ValueError if a template is broken

    def test_every_document_group_is_usable(self, code):
        for name, group in load_rules(code)["required_documents"].items():
            assert group["group"] in ("ANY_ONE", "ALL_MANDATORY"), name
            assert group["options"], name
            assert group.get("label"), name


class TestLoadRules:
    def test_service_code_is_case_insensitive(self):
        assert load_rules("income_cert")["service_code"] == "INCOME_CERT"

    @pytest.mark.parametrize("code", ["", "NOPE", "../secrets", "../../etc/passwd", "income_rules.json"])
    def test_unknown_or_malicious_codes_are_refused(self, code):
        with pytest.raises(UnknownServiceError):
            load_rules(code)


class TestFormMapping:
    def test_income_draft_is_ready_when_the_profile_is_complete(self):
        profile = UserProfile(name="Rahul Sharma", district="Pune", address="12 MG Road, Pune 411001")
        draft = map_form_fields("INCOME_CERT", profile, [])
        assert draft.ready_for_approval and draft.missing_fields == []
        assert draft.form_fields == {
            "applicant_name": "Rahul Sharma",
            "state": "Maharashtra",
            "district": "Pune",
            "address": "12 MG Road, Pune 411001",
            "certificate_purpose": "Income Certificate",
        }

    def test_nothing_is_invented_for_missing_details(self):
        draft = map_form_fields("CASTE_CERT", UserProfile(name="Rahul Sharma"), [])
        assert not draft.ready_for_approval
        assert set(draft.missing_fields) == {"district", "address", "caste_category", "caste_name"}

    def test_ncl_draft_carries_income_and_caste_certificate_flag(self):
        profile = UserProfile(
            name="A B", district="Pune", address="12 MG Road, Pune",
            caste_category="OBC", caste_name="Kunbi",
            annual_family_income=500000, has_caste_certificate=False,
        )
        draft = map_form_fields("NCL_CERT", profile, [])
        assert draft.form_fields["annual_family_income"] == 500000
        assert draft.form_fields["has_caste_certificate"] is False  # False is an answer, not missing
        assert draft.ready_for_approval

    def test_extracted_document_data_is_attached(self):
        docs = [{"document_type": "Aadhaar Card", "extracted_data": {"full_text": "x"}}]
        draft = map_form_fields("INCOME_CERT", UserProfile(), docs)
        assert draft.form_fields["extracted_from_documents"] == {"Aadhaar Card": {"full_text": "x"}}

    def test_unknown_service_is_refused(self):
        with pytest.raises(UnknownServiceError):
            map_form_fields("NOPE", UserProfile(), [])
