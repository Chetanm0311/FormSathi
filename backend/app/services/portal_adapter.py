"""Government portal adapter.

FormSathi never talks to a government system directly from the chat or the API
routes. It hands a finished, user-approved application to a `GovernmentPortalAdapter`,
and the adapter decides where it goes:

  * MockPortalAdapter        (GOV_PORTAL_MODE=mock)        — hackathon / demo.
        Nothing leaves our system. The caller stores the application in our own
        database, and every result is labelled SIMULATED so it can never be mistaken
        for a real submission.
  * AuthorizedPortalAdapter  (GOV_PORTAL_MODE=authorized)  — production.
        Placeholder for a real government API. It needs official credentials and an
        approved integration, so it deliberately fails loudly until implemented.

Switching from demo to production is a config change plus implementing one class —
no chat, API or database code changes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.config import settings


@dataclass
class PortalSubmission:
    """What we hand to the portal: a complete, user-approved application."""

    application_id: str
    service_code: str
    applicant: dict  # the filled-in form fields
    documents: list[dict]  # [{"document_id", "document_type", "filename"}]
    user_approved: bool = True


@dataclass
class PortalReceipt:
    """What the portal gives back."""

    external_application_id: str
    portal: str
    status: str  # e.g. SIMULATED_SUCCESS
    message: str
    is_simulated: bool
    metadata: dict = field(default_factory=dict)


class PortalSubmissionError(Exception):
    """The portal could not accept the application."""


class GovernmentPortalAdapter(ABC):
    integration_mode: str  # stored on GovernmentSubmission.integration_mode

    @abstractmethod
    async def submit(self, submission: PortalSubmission) -> PortalReceipt:
        """Send an approved application to the portal and return its receipt."""


class MockPortalAdapter(GovernmentPortalAdapter):
    """Simulated Aaple Sarkar. Accepts anything that was approved by the user."""

    integration_mode = "MOCK"
    portal_name = "AapleSarkar_SIMULATOR"

    async def submit(self, submission: PortalSubmission) -> PortalReceipt:
        if not submission.user_approved:
            raise PortalSubmissionError("The applicant has not approved this application")

        year = datetime.now(timezone.utc).year
        reference = f"FS-MH-{year}-{submission.application_id.replace('-', '')[:8].upper()}"
        return PortalReceipt(
            external_application_id=reference,
            portal=self.portal_name,
            status="SIMULATED_SUCCESS",
            message=(
                "SIMULATED: this is a demo submission, NOT an actual government submission. "
                "The official application must still be filed on the Aaple Sarkar portal."
            ),
            is_simulated=True,
            metadata={
                "portal": self.portal_name,
                "status": "SIMULATED_SUCCESS",
                "simulated": True,
                "service_code": submission.service_code,
                "document_count": len(submission.documents),
            },
        )


class AuthorizedPortalAdapter(GovernmentPortalAdapter):
    """Real government integration — to be implemented once credentials are approved."""

    integration_mode = "AUTHORIZED_API"

    async def submit(self, submission: PortalSubmission) -> PortalReceipt:
        raise PortalSubmissionError(
            "Authorized government API mode is not available yet. "
            "Set GOV_PORTAL_MODE=mock to run the demo."
        )


def get_portal_adapter() -> GovernmentPortalAdapter:
    """Return the adapter selected by GOV_PORTAL_MODE."""
    if settings.gov_portal_mode.lower() == "authorized":
        return AuthorizedPortalAdapter()
    return MockPortalAdapter()
