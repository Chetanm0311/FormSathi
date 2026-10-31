"""Non-Creamy Layer Certificate specialist agent.

Income limit rule (≤ ₹8 lakh/year) and caste certificate dependency
are evaluated deterministically — not by LLM.
"""

from app.agents.base_cert_agent import BaseCertAgent
from app.agents.state import (
    ApplicationDraft,
    EligibilityConditionResult,
    EligibilityResult,
    UserProfile,
    ValidationResult,
)

# NCL income ceiling per current Maharashtra GR (update via rules JSON)
_NCL_INCOME_CEILING = 800_000  # ₹8,00,000


class NonCreamlierAgent(BaseCertAgent):
    service_code = "NCL_CERT"

    # ── Deterministic eligibility evaluation ─────────────────────────────

    def _evaluate_eligibility(self, profile: UserProfile) -> EligibilityResult:
        conditions: list[EligibilityConditionResult] = []
        missing: list[str] = []

        # Rule NCL_ELIG_001: Maharashtra resident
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

        # Rule NCL_ELIG_002: Must have a caste certificate
        if profile.has_caste_certificate is None:
            missing.append("whether you have a caste certificate")
            conditions.append(
                EligibilityConditionResult(
                    condition="Has caste certificate",
                    satisfied=False,
                    explanation="Not confirmed whether applicant has a caste certificate",
                )
            )
        else:
            conditions.append(
                EligibilityConditionResult(
                    condition="Has caste certificate",
                    satisfied=bool(profile.has_caste_certificate),
                    explanation=(
                        "Caste certificate available"
                        if profile.has_caste_certificate
                        else "Caste certificate is mandatory for NCL. Please apply for it first."
                    ),
                )
            )

        # Rule NCL_ELIG_003: Annual family income ≤ ₹8 lakh
        if profile.annual_family_income is None:
            missing.append("annual family income")
            conditions.append(
                EligibilityConditionResult(
                    condition=f"Annual family income ≤ ₹{_NCL_INCOME_CEILING:,}",
                    satisfied=False,
                    explanation="Annual family income not provided",
                )
            )
        else:
            satisfies_income = profile.annual_family_income <= _NCL_INCOME_CEILING
            conditions.append(
                EligibilityConditionResult(
                    condition=f"Annual family income ≤ ₹{_NCL_INCOME_CEILING:,}",
                    satisfied=satisfies_income,
                    explanation=(
                        f"Family income ₹{profile.annual_family_income:,.0f} is within the NCL limit"
                        if satisfies_income
                        else f"Family income ₹{profile.annual_family_income:,.0f} exceeds the NCL ceiling of ₹{_NCL_INCOME_CEILING:,}"
                    ),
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
                "All NCL eligibility conditions satisfied"
                if outcome == "POTENTIALLY_ELIGIBLE"
                else "; ".join(c.explanation for c in conditions if not c.satisfied)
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

        def _check_group(group_key: str, group_label: str, mandatory_all: bool = False) -> None:
            group = required_groups.get(group_key, {})
            options = [_normalize(o) for o in group.get("options", [])]
            if mandatory_all:
                # ALL documents in this group are required
                for opt in options:
                    found = opt in normalized_uploaded or any(opt in t or t in opt for t in normalized_uploaded)
                    checklist.append(
                        {
                            "requirement_type": group_key,
                            "document_name": opt.title(),
                            "status": "AVAILABLE" if found else "MISSING",
                            "notes": "Mandatory document",
                        }
                    )
            else:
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
        _check_group("mandatory_documents", "Mandatory: Income Proof + Caste Certificate", mandatory_all=True)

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
            "annual_family_income": profile.annual_family_income,
            "has_caste_certificate": profile.has_caste_certificate,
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
