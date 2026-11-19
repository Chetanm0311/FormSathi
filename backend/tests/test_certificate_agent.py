"""The certificate agent only calls the validators and words their results (no LLM)."""

import pytest

from app.agents.certificate_agent import CertificateAgent, get_certificate_agent
from app.validation.models import WorkflowStep
from app.validation.rules import UnknownServiceError


async def test_eligibility_node_records_what_the_validator_decided():
    agent = CertificateAgent("NCL_CERT")
    update = await agent.node_check_eligibility(
        {"user_profile": {"state": "Maharashtra", "has_caste_certificate": True, "annual_family_income": 900000}}
    )
    assert update["eligibility_result"]["outcome"] == "NOT_ELIGIBLE"
    assert update["eligibility_result"]["evaluated_by"] == "RULES_ENGINE"
    assert update["current_step"] == WorkflowStep.ELIGIBILITY_ASSESSED.value
    assert "exceeds" in update["messages"][0].content


async def test_eligibility_node_asks_for_what_is_missing():
    update = await CertificateAgent("INCOME_CERT").node_check_eligibility({"user_profile": {"state": "Maharashtra"}})
    assert update["pending_questions"] == ["district name"]
    assert "district name" in update["messages"][0].content


async def test_document_node_stays_pending_until_the_checklist_is_complete():
    agent = CertificateAgent("INCOME_CERT")
    update = await agent.node_validate_documents({"uploaded_documents": [{"document_type": "Aadhaar Card"}]})
    assert update["current_step"] == WorkflowStep.DOCUMENTS_PENDING.value
    assert "Proof of Income" in update["messages"][0].content


async def test_draft_node_lists_missing_fields():
    update = await CertificateAgent("CASTE_CERT").node_generate_draft(
        {"user_profile": {"name": "Rahul Sharma"}, "uploaded_documents": []}
    )
    assert update["application_draft"]["ready_for_approval"] is False
    assert "caste_category" in update["messages"][0].content


def test_nodes_are_registered_under_the_names_the_orchestrator_uses():
    assert set(CertificateAgent("NCL_CERT").get_nodes()) == {
        "ncl_cert_check_eligibility",
        "ncl_cert_validate_documents",
        "ncl_cert_generate_draft",
        "ncl_cert_explain_portal",
    }


def test_one_shared_agent_per_certificate():
    assert get_certificate_agent("INCOME_CERT") is get_certificate_agent("INCOME_CERT")


def test_unsupported_service_is_refused():
    with pytest.raises(UnknownServiceError):
        CertificateAgent("DOMICILE_CERT")
