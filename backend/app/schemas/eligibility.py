"""Eligibility check schemas."""

from typing import Optional

from pydantic import BaseModel


class EligibilityCheckRequest(BaseModel):
    service_code: str  # INCOME_CERT | CASTE_CERT | NCL_CERT
    user_data: dict  # user-provided profile fields


class EligibilityConditionResult(BaseModel):
    condition: str
    satisfied: bool
    explanation: str


class EligibilityResult(BaseModel):
    service_code: str
    outcome: str  # POTENTIALLY_ELIGIBLE | NOT_ELIGIBLE | INSUFFICIENT_INFO
    conditions: list[EligibilityConditionResult]
    explanation: str
    missing_information: list[str]
    # Source of rule evaluation — never "LLM" for eligibility
    evaluated_by: str = "RULES_ENGINE"
