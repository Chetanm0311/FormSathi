"""Unit tests for deterministic eligibility rule evaluation.

These tests do NOT call any LLM and need no agent: eligibility is decided by the rules
engine in app.validation.eligibility, from the rules in knowledge_base/rules/*.json.
Run with: pytest tests/test_eligibility.py -v
"""

import copy

from app.validation import eligibility
from app.validation.eligibility import evaluate_eligibility
from app.validation.models import UserProfile
from app.validation.rules import load_rules

# ── Income Certificate ────────────────────────────────────────────────────────


class TestIncomeCertEligibility:
    def evaluate(self, profile):
        return evaluate_eligibility("INCOME_CERT", profile)

    def test_eligible_with_full_profile(self):
        profile = UserProfile(name="Ravi Kumar", state="Maharashtra", district="Pune")
        result = self.evaluate(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"
        assert all(c.satisfied for c in result.conditions)
        assert result.evaluated_by == "RULES_ENGINE"

    def test_not_eligible_wrong_state(self):
        profile = UserProfile(name="Ravi Kumar", state="Gujarat", district="Surat")
        result = self.evaluate(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        assert any(not c.satisfied for c in result.conditions)
        assert "Gujarat" in result.explanation

    def test_insufficient_info_no_state(self):
        profile = UserProfile(name="Ravi Kumar")
        result = self.evaluate(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert "state of residence" in result.missing_information

    def test_insufficient_info_no_district(self):
        profile = UserProfile(state="Maharashtra")
        result = self.evaluate(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert "district name" in result.missing_information

    def test_blank_district_counts_as_missing(self):
        result = self.evaluate(UserProfile(state="Maharashtra", district="   "))
        assert result.outcome == "INSUFFICIENT_INFO"

    def test_case_insensitive_state(self):
        profile = UserProfile(state="maharashtra", district="Nashik")
        result = self.evaluate(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"

    def test_service_code_is_case_insensitive(self):
        profile = UserProfile(state="Maharashtra", district="Pune")
        assert evaluate_eligibility("income_cert", profile).outcome == "POTENTIALLY_ELIGIBLE"


# ── Caste Certificate ─────────────────────────────────────────────────────────


class TestCasteCertEligibility:
    def evaluate(self, profile):
        return evaluate_eligibility("CASTE_CERT", profile)

    def test_eligible_with_full_profile(self):
        profile = UserProfile(
            name="Sunita Pawar",
            state="Maharashtra",
            district="Nagpur",
            caste_category="OBC",
            caste_name="Kunbi",
        )
        assert self.evaluate(profile).outcome == "POTENTIALLY_ELIGIBLE"

    def test_not_eligible_no_caste_category(self):
        profile = UserProfile(state="Maharashtra", district="Pune")
        result = self.evaluate(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert any("caste category" in m for m in result.missing_information)

    def test_not_eligible_wrong_state(self):
        profile = UserProfile(
            state="Karnataka",
            district="Bengaluru",
            caste_category="SC",
            caste_name="Chamar",
        )
        assert self.evaluate(profile).outcome == "NOT_ELIGIBLE"


# ── Non-Creamy Layer Certificate ──────────────────────────────────────────────


class TestNCLEligibility:
    def evaluate(self, profile):
        return evaluate_eligibility("NCL_CERT", profile)

    def test_eligible_below_income_limit(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Aurangabad",
            has_caste_certificate=True,
            annual_family_income=600_000,
        )
        assert self.evaluate(profile).outcome == "POTENTIALLY_ELIGIBLE"

    def test_not_eligible_above_income_limit(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=True,
            annual_family_income=900_000,
        )
        result = self.evaluate(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        income_condition = next(c for c in result.conditions if "income" in c.condition.lower())
        assert not income_condition.satisfied
        assert "exceeds" in income_condition.explanation

    def test_not_eligible_no_caste_certificate(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=False,
            annual_family_income=400_000,
        )
        result = self.evaluate(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        caste_condition = next(c for c in result.conditions if "caste" in c.condition.lower())
        assert not caste_condition.satisfied

    def test_insufficient_info_missing_income(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=True,
        )
        result = self.evaluate(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert "annual family income" in result.missing_information

    def test_boundary_exactly_at_limit(self):
        """Income exactly at ₹8,00,000 should be eligible (≤ rule)."""
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=True,
            annual_family_income=800_000,
        )
        assert self.evaluate(profile).outcome == "POTENTIALLY_ELIGIBLE"


# ── The rules are data ────────────────────────────────────────────────────────


class TestRulesAreData:
    def test_changing_the_income_ceiling_in_the_rules_changes_the_outcome(self, monkeypatch):
        """The ₹8 lakh ceiling lives in ncl_rules.json, not in code: edit it and the answer moves."""
        profile = UserProfile(
            state="Maharashtra", has_caste_certificate=True, annual_family_income=600_000
        )
        assert evaluate_eligibility("NCL_CERT", profile).outcome == "POTENTIALLY_ELIGIBLE"

        stricter = copy.deepcopy(load_rules("NCL_CERT"))
        for rule in stricter["eligibility_rules"]:
            if rule["field"] == "annual_family_income":
                rule["value"] = 500_000
        monkeypatch.setattr(eligibility, "load_rules", lambda _code: stricter)

        result = evaluate_eligibility("NCL_CERT", profile)
        assert result.outcome == "NOT_ELIGIBLE"
        assert "500,000" in result.explanation
