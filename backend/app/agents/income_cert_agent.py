"""Income Certificate specialist agent.

Eligibility rules are evaluated deterministically from income_rules.json.
"""

from app.agents.base_cert_agent import BaseCertAgent
from app.agents.state import (
    ApplicationDraft,
    EligibilityConditionResult,
    EligibilityResult,
    UserProfile,
    ValidationResult,
)


class IncomeCertAgent(BaseCertAgent):
    service_code = "INCOME_CERT"

    # ── Deterministic eligibility evaluation ─────────────────────────────

    def _evaluate_eligibility(self, profile: UserProfile) -> EligibilityResult:
        conditions: list[EligibilityConditionResult] = []
        missing: list[str] = []

        # Rule INCOME_ELIG_001: Must be Maharashtra resident
        if profile.state is None:
            missing.append("state of residence")
            conditions.append(
                EligibilityConditionResult(
                    condition="Resident of Maharashtra",
                    satisfied=False,
                    explanation="State of residence not provided",
                )
            )
        else:
            satisfied = profile.state.strip().lower() == "maharashtra"
            conditions.append(
                EligibilityConditionResult(
                    condition="Resident of Maharashtra",
                    satisfied=satisfied,
                    explanation=(
                        "Applicant is a Maharashtra resident"
                        if satisfied
                        else f"Applicant is from {profile.state}, not Maharashtra"
                    ),
                )
            )

        # Rule INCOME_ELIG_002: Must provide district
        if not profile.district:
            missing.append("district name")
            conditions.append(
                EligibilityConditionResult(
                    condition="Valid district provided",
                    satisfied=False,
                    explanation="District name not provided",
                )
            )
        else:
            conditions.append(
                EligibilityConditionResult(
                    condition="Valid district provided",
                    satisfied=True,
                    explanation=f"District: {profile.district}",
                )
            )

        if missing:
            outcome = "INSUFFICIENT_INFO"
        elif all(c.satisfied for c in conditions):
            outcome = "POTENTIALLY_ELIGIBLE"
        else:
            outcome = "NOT_ELIGIBLE"

        return EligibilityResult(
            outcome=outcome,
            conditions=conditions,
            explanation=self._eligibility_summary(outcome, conditions),
            missing_information=missing,
        )

    def _eligibility_summary(
        self, outcome: str, conditions: list[EligibilityConditionResult]
    ) -> str:
        if outcome == "POTENTIALLY_ELIGIBLE":
            return "All basic eligibility conditions satisfied."
        failed = [c.condition for c in conditions if not c.satisfied]
        return f"Conditions not met: {', '.join(failed)}"

    # ── Document checklist ────────────────────────────────────────────────

    def _build_document_checklist(self, docs: list[dict]) -> ValidationResult:
        uploaded_types = {d.get("document_type", "").upper() for d in docs}
        required_groups = self.rules["required_documents"]

        checklist = []

        def _normalize(s: str) -> str:
            """Normalize document type for fuzzy matching: upper, strip, replace _ with space."""
            return s.upper().strip().replace("_", " ")

        normalized_uploaded = {_normalize(t) for t in uploaded_types}

        def _check_group(group_key: str, group_label: str) -> None:
            group = required_groups.get(group_key, {})
            options = [_normalize(o) for o in group.get("options", [])]
            found = bool(normalized_uploaded & set(options)) or any(
                any(opt in t or t in opt for opt in options) for t in normalized_uploaded
            )
            status = "AVAILABLE" if found else "MISSING"
            checklist.append(
                {
                    "requirement_type": group_key,
                    "document_name": group_label,
                    "status": status,
                    "notes": "Any one of the listed documents is acceptable",
                }
            )

        _check_group("proof_of_identity", "Proof of Identity (any one)")
        _check_group("proof_of_address", "Proof of Address (any one)")
        _check_group("proof_of_income", "Proof of Income (any one)")

        missing = sum(1 for i in checklist if i["status"] == "MISSING")
        needs_review = sum(1 for i in checklist if i["status"] == "NEEDS_REVIEW")

        return ValidationResult(
            is_complete=(missing == 0),
            checklist=checklist,
            missing_count=missing,
            needs_review_count=needs_review,
        )

    # ── Form field mapping ────────────────────────────────────────────────

    def _map_form_fields(
        self, profile: UserProfile, docs: list[dict]
    ) -> ApplicationDraft:
        fields: dict = {
            "applicant_name": profile.name,
            "state": profile.state or "Maharashtra",
            "district": profile.district,
            "address": profile.address,
            "certificate_purpose": "Income Certificate",
        }
        missing = [k for k, v in fields.items() if v is None]

        # Append extracted doc data
        for doc in docs:
            if doc.get("extracted_data"):
                fields.setdefault("extracted_from_documents", {})
                fields["extracted_from_documents"][doc["document_type"]] = doc["extracted_data"]

        return ApplicationDraft(
            form_fields=fields,
            missing_fields=missing,
            ready_for_approval=(len(missing) == 0),
        )
