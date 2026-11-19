"""Admin review agent — helps an admin validate a submitted application.

It produces an ADVISORY report: a list of findings, a recommendation and a short summary.
The admin always makes the decision; nothing here approves or rejects anything.

Division of labour (same principle as the citizen chat):
  * app.validation.admin_checks produces every finding and the recommendation: required
    documents against the official rules, eligibility re-evaluated from the submitted data,
    form completeness, whether the applicant's name appears in each document's OCR text,
    document readability, and duplicate applications.
  * The LLM writes ONLY a 2-3 sentence plain-language summary for the officer, using the
    role prompt in app/prompts/admin_review/role.md. It is shown the check names and
    PASS/WARN/FAIL results only — never names, addresses, amounts or document text.
  * If the LLM is unavailable, the scripted summary is used instead.

Role prompt: app/prompts/admin_review/role.md
Provider:    resolved via AGENT_LLM_OVERRIDES key "admin_review", falling back to LLM_PROVIDER
"""

from datetime import datetime, timezone

from app.agents.base import BaseAgent
from app.core.logging import logger
from app.schemas.admin import AiFinding, AiReview
from app.validation.admin_checks import (
    Finding,
    decide,
    run_checks,
    scripted_summary,
    suggested_note,
)


class AdminReviewAgent(BaseAgent):
    """Runs deterministic checks on a submitted application and optionally summarises them."""

    agent_name = "admin_review"
    temperature = 0.2
    llm_timeout = 20  # officer queue: keep it snappy

    async def review(
        self,
        service_code: str,
        form_fields: dict,
        documents: list[dict],
        other_applications: list[dict],
        *,
        use_llm: bool = True,
    ) -> AiReview:
        """Run every check and assemble the AI review report.

        Args:
            service_code:        e.g. "INCOME_CERT"
            form_fields:         the application's form data (no personal values to LLM)
            documents:           list of document records (type + verification status only)
            other_applications:  prior applications for duplicate detection
            use_llm:             set False to skip the LLM summary (fast triage)

        Returns:
            AiReview with recommendation, summary, findings and audit metadata.
        """
        # ── VALIDATION (deterministic) ──────────────────────────────────────
        findings = run_checks(service_code, form_fields, documents, other_applications)
        recommendation = decide(findings)
        logger.info("[admin_review] recommendation: %s, checks: %d", recommendation, len(findings))

        # ── AGENT (natural language only) ───────────────────────────────────
        llm_used = False
        summary = ""
        if use_llm:
            # Build a context that exposes ONLY check names and PASS/WARN/FAIL results.
            lines = "\n".join(f"{f.status} — {f.check}" for f in findings)
            summary = await self._llm_say(
                task=(
                    f"Automated recommendation: {recommendation}\n\n"
                    f"Check results:\n{lines}\n\n"
                    "Write 2-3 plain sentences summarising these results for the reviewing officer."
                ),
                fallback="",  # empty string triggers the scripted fallback below
            )
            llm_used = bool(summary)

        return AiReview(
            recommendation=recommendation,
            summary=summary or scripted_summary(findings, recommendation),
            suggested_note=suggested_note(findings, recommendation),
            findings=[AiFinding(**f.model_dump()) for f in findings],
            generated_at=datetime.now(timezone.utc),
            used_llm=llm_used,
        )


# ── Module-level helper for callers that don't want to instantiate the class ──

async def review(
    service_code: str,
    form_fields: dict,
    documents: list[dict],
    other_applications: list[dict],
    *,
    use_llm: bool = True,
) -> AiReview:
    """Convenience wrapper: creates an AdminReviewAgent and calls .review()."""
    return await AdminReviewAgent().review(
        service_code, form_fields, documents, other_applications, use_llm=use_llm
    )
