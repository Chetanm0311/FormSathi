"""Caste Certificate specialist agent.

Eligibility rules are evaluated deterministically from caste_rules.json.
"""

from app.agents.base_cert_agent import BaseCertAgent
from app.agents.state import (
    ApplicationDraft,
    EligibilityConditionResult,
    EligibilityResult,
    UserProfile,
    ValidationResult,
)


class CasteCertAgent(BaseCertAgent):
    service_code = "CASTE_CERT"

    # ── Deterministic eligibility evaluation ─────────────────────────────

    def _evaluate_eligibility(self, profile: UserProfile) -> EligibilityResult:
        conditions: list[EligibilityConditionResult] = []
        missing: list[str] = []

        # Rule CASTE_ELIG_001: Maharashtra resident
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

        # Rule CASTE_ELIG_002: Recognized caste category
        if not profile.caste_category:
            missing.append("caste category (SC/ST/OBC/VJNT/SBC etc.)")
            conditions.append(
                EligibilityConditionResult(
                    condition="Recognized caste category",
                    satisfied=False,
                    explanation="Caste category not provided",
                )
            )
        else:
            conditions.append(
                EligibilityConditionResult(
                    condition="Recognized caste category",
                    satisfied=True,
                    explanation=f"Category: {profile.caste_category}",
                )
            )

        # Rule CASTE_ELIG_003: Caste name
        if not profile.caste_name:
            missing.append("specific caste name")
            conditions.append(
                EligibilityConditionResult(
                    condition="Caste name provided",
                    satisfied=False,
                    explanation="Specific caste name not provided",
                )
            )
        else:
            conditions.append(
                EligibilityConditionResult(
                    condition="Caste name provided",
                    satisfied=True,
                    explanation=f"Caste: {profile.caste_name}",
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
            explanation=(
                "All conditions satisfied"
                if outcome == "POTENTIALLY_ELIGIBLE"
                else f"Issues: {'; '.join(c.explanation for c in conditions if not c.satisfied)}"
            ),
            missing_information=missing,
        )

    # ── Document checklist ────────────────────────────────────────────────

    def _build_document_checklist(self, docs: list[dict]) -> ValidationResult:
        uploaded_types = {d.get("document_type", "").upper() for d in docs}
        required_groups = self.rules["required_documents"]
        checklist = []

        def _normalize(s: str) -> str:
            return s.upper().strip().replace("_", " ")

        normalized_uploaded = {_normalize(t) for t in uploaded_types}

        def _check_group(group_key: str, group_label: str) -> None:
            group = required_groups.get(group_key, {})
            options = [_normalize(o) for o in group.get("options", [])]
            found = bool(normalized_uploaded & set(options)) or any(
                any(opt in t or t in opt for opt in options) for t in normalized_uploaded
            )
            checklist.append(
                {
                    "requirement_type": group_key,
                    "document_name": group_label,
                    "status": "AVAILABLE" if found else "MISSING",
                    "notes": "Any one of the listed documents is acceptable",
                }
            )

        _check_group("proof_of_identity", "Proof of Identity (any one)")
        _check_group("proof_of_address", "Proof of Address (any one)")
        _check_group("other_documents", "Supporting Caste Documents (any one)")

        missing = sum(1 for i in checklist if i["status"] == "MISSING")
        return ValidationResult(
            is_complete=(missing == 0),
            checklist=checklist,
            missing_count=missing,
            needs_review_count=0,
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
            "caste_category": profile.caste_category,
            "caste_name": profile.caste_name,
        }
        missing = [k for k, v in fields.items() if v is None]
        for doc in docs:
            if doc.get("extracted_data"):
                fields.setdefault("extracted_from_documents", {})
                fields["extracted_from_documents"][doc["document_type"]] = doc["extracted_data"]

        return ApplicationDraft(
            form_fields=fields,
            missing_fields=missing,
            ready_for_approval=(len(missing) == 0),
        )
