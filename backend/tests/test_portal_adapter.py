"""Tests for the government portal adapter (demo simulator vs. production placeholder)."""

import pytest

from app.core.config import settings
from app.services.portal_adapter import (
    AuthorizedPortalAdapter,
    MockPortalAdapter,
    PortalSubmission,
    PortalSubmissionError,
    get_portal_adapter,
)


def _submission(approved=True) -> PortalSubmission:
    return PortalSubmission(
        application_id="12345678-aaaa-bbbb-cccc-1234567890ab",
        service_code="INCOME_CERT",
        applicant={"applicant_name": "Rahul Sharma"},
        documents=[{"document_id": "d1"}],
        user_approved=approved,
    )


async def test_mock_portal_labels_everything_simulated():
    receipt = await MockPortalAdapter().submit(_submission())
    assert receipt.is_simulated
    assert receipt.status == "SIMULATED_SUCCESS"
    assert receipt.portal == "AapleSarkar_SIMULATOR"
    assert receipt.external_application_id.startswith("FS-MH-")
    assert "NOT an actual government submission" in receipt.message


async def test_mock_portal_refuses_unapproved_applications():
    with pytest.raises(PortalSubmissionError):
        await MockPortalAdapter().submit(_submission(approved=False))


async def test_authorized_mode_fails_loudly_until_implemented():
    with pytest.raises(PortalSubmissionError):
        await AuthorizedPortalAdapter().submit(_submission())


def test_adapter_is_chosen_by_config(monkeypatch):
    monkeypatch.setattr(settings, "gov_portal_mode", "mock")
    assert isinstance(get_portal_adapter(), MockPortalAdapter)
    monkeypatch.setattr(settings, "gov_portal_mode", "authorized")
    assert isinstance(get_portal_adapter(), AuthorizedPortalAdapter)
