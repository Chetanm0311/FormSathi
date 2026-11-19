"""Eligibility: the rules are data (knowledge_base/rules/*.json), the evaluation is code.

Each rule in a service's `eligibility_rules` names a profile field, an operator and, for
some operators, a value:

    {"rule_id": "NCL_ELIG_003", "field": "annual_family_income",
     "operator": "less_than_or_equal", "value": 800000,
     "label": "...", "missing_label": "...", "missing_message": "...",
     "pass_message": "...", "fail_message": "..."}

so a new income ceiling is a one-line JSON change. The message templates may use
{actual} (what the applicant gave) and {limit} (the rule's value).

Outcomes, same as the API has always returned:
  INSUFFICIENT_INFO     something the rules need has not been given yet
  NOT_ELIGIBLE          everything given, at least one condition fails
  POTENTIALLY_ELIGIBLE  everything given, every condition holds

Pure functions: no LLM, no database. An agent may word the result; it cannot change it.
"""

from typing import Any, Optional

from app.validation.models import EligibilityConditionResult, EligibilityResult, UserProfile
from app.validation.rules import load_rules


def _equals(actual: Any, expected: Any) -> bool:
    if isinstance(expected, bool):
        return bool(actual) == expected
    if isinstance(expected, str):
        return str(actual).strip().lower() == expected.strip().lower()
    return actual == expected


def _at_most(actual: Any, limit: Any) -> bool:
    return float(actual) <= float(limit)


def _is_present(_actual: Any, _limit: Any) -> bool:
    return True  # whether the value is there at all is decided by _is_missing


_OPERATORS = {
    "equals": _equals,
    "less_than_or_equal": _at_most,
    "not_empty": _is_present,
}

SUPPORTED_OPERATORS = tuple(_OPERATORS)


def _is_missing(operator: str, actual: Any) -> bool:
    if actual is None:
        return True
    return operator == "not_empty" and isinstance(actual, str) and not actual.strip()


def evaluate_rule(rule: dict, actual: Any) -> tuple[EligibilityConditionResult, Optional[str]]:
    """Check one rule. Returns the condition result and, if the value is missing, what to ask for."""
    operator = rule["operator"]
    if operator not in _OPERATORS:
        raise ValueError(f"Rule {rule.get('rule_id')} uses an unsupported operator '{operator}'")

    limit = rule.get("value")
    context = {"actual": actual, "limit": limit}
    label = rule["label"].format(**context)

    if _is_missing(operator, actual):
        condition = EligibilityConditionResult(
            condition=label, satisfied=False, explanation=rule["missing_message"]
        )
        return condition, rule["missing_label"]

    satisfied = _OPERATORS[operator](actual, limit)
    template = rule["pass_message"] if satisfied else rule.get("fail_message", rule["description"])
    condition = EligibilityConditionResult(
        condition=label, satisfied=satisfied, explanation=template.format(**context)
    )
    return condition, None


def evaluate_eligibility(service_code: str, profile: UserProfile) -> EligibilityResult:
    """Evaluate every eligibility rule of a service against what the applicant has said."""
    rules = load_rules(service_code)
    values = profile.model_dump()

    conditions: list[EligibilityConditionResult] = []
    missing: list[str] = []
    for rule in rules["eligibility_rules"]:
        condition, missing_label = evaluate_rule(rule, values.get(rule["field"]))
        conditions.append(condition)
        if missing_label:
            missing.append(missing_label)

    if missing:
        outcome = "INSUFFICIENT_INFO"
    elif all(c.satisfied for c in conditions):
        outcome = "POTENTIALLY_ELIGIBLE"
    else:
        outcome = "NOT_ELIGIBLE"

    if outcome == "POTENTIALLY_ELIGIBLE":
        explanation = "All eligibility conditions satisfied."
    else:
        explanation = "; ".join(c.explanation for c in conditions if not c.satisfied)

    return EligibilityResult(
        outcome=outcome,
        conditions=conditions,
        explanation=explanation,
        missing_information=missing,
    )
