"""Unit tests for deterministic eligibility rule evaluation.

These tests do NOT call any LLM — they test the rules engine directly.
Run with: pytest tests/test_eligibility.py -v
"""

import pytest

from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import UserProfile


# ── Income Certificate ────────────────────────────────────────────────────────


class TestIncomeCertEligibility:
    def setup_method(self):
        self.agent = IncomeCertAgent()

    def test_eligible_with_full_profile(self):
        profile = UserProfile(name="Ravi Kumar", state="Maharashtra", district="Pune")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"
        assert all(c.satisfied for c in result.conditions)
        assert result.evaluated_by == "RULES_ENGINE"

    def test_not_eligible_wrong_state(self):
        profile = UserProfile(name="Ravi Kumar", state="Gujarat", district="Surat")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        assert any(not c.satisfied for c in result.conditions)

    def test_insufficient_info_no_state(self):
        profile = UserProfile(name="Ravi Kumar")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert "state of residence" in result.missing_information

    def test_insufficient_info_no_district(self):
        profile = UserProfile(state="Maharashtra")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert "district name" in result.missing_information

    def test_case_insensitive_state(self):
        profile = UserProfile(state="maharashtra", district="Nashik")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"


# ── Caste Certificate ─────────────────────────────────────────────────────────


class TestCasteCertEligibility:
    def setup_method(self):
        self.agent = CasteCertAgent()

    def test_eligible_with_full_profile(self):
        profile = UserProfile(
            name="Sunita Pawar",
            state="Maharashtra",
            district="Nagpur",
            caste_category="OBC",
            caste_name="Kunbi",
        )
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"

    def test_not_eligible_no_caste_category(self):
        profile = UserProfile(state="Maharashtra", district="Pune")
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "INSUFFICIENT_INFO"
        assert any("caste category" in m for m in result.missing_information)

    def test_not_eligible_wrong_state(self):
        profile = UserProfile(
            state="Karnataka",
            district="Bengaluru",
            caste_category="SC",
            caste_name="Chamar",
        )
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "NOT_ELIGIBLE"


# ── Non-Creamy Layer Certificate ──────────────────────────────────────────────


class TestNCLEligibility:
    def setup_method(self):
        self.agent = NonCreamlierAgent()

    def test_eligible_below_income_limit(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Aurangabad",
            has_caste_certificate=True,
            annual_family_income=600_000,
        )
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"

    def test_not_eligible_above_income_limit(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=True,
            annual_family_income=900_000,
        )
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        income_condition = next(
            c for c in result.conditions if "income" in c.condition.lower()
        )
        assert not income_condition.satisfied

    def test_not_eligible_no_caste_certificate(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=False,
            annual_family_income=400_000,
        )
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "NOT_ELIGIBLE"
        caste_condition = next(
            c for c in result.conditions if "caste" in c.condition.lower()
        )
        assert not caste_condition.satisfied

    def test_insufficient_info_missing_income(self):
        profile = UserProfile(
            state="Maharashtra",
            district="Pune",
            has_caste_certificate=True,
        )
        result = self.agent._evaluate_eligibility(profile)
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
        result = self.agent._evaluate_eligibility(profile)
        assert result.outcome == "POTENTIALLY_ELIGIBLE"
