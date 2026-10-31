"""Unit tests for document checklist validation."""

import pytest

from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.non_creamiliar_agent import NonCreamlierAgent


class TestIncomeDocumentChecklist:
    def setup_method(self):
        self.agent = IncomeCertAgent()

    def test_complete_when_all_groups_covered(self):
        # Use normalized document type names (underscores normalized to spaces during matching)
        docs = [
            {"document_type": "AADHAAR CARD"},   # matches "Aadhaar Card" in identity options
            {"document_type": "RATION CARD"},    # matches "Ration Card" in address options
            {"document_type": "INCOME TAX STATEMENT LETTER"},  # matches income proof
        ]
        result = self.agent._build_document_checklist(docs)
        assert result.is_complete

    def test_incomplete_missing_income_proof(self):
        docs = [
            {"document_type": "AADHAAR_CARD"},
            {"document_type": "VOTER_ID"},
        ]
        result = self.agent._build_document_checklist(docs)
        assert not result.is_complete
        assert result.missing_count >= 1

    def test_empty_docs_all_missing(self):
        result = self.agent._build_document_checklist([])
        assert not result.is_complete
        assert result.missing_count == 3  # identity + address + income


class TestNCLDocumentChecklist:
    def setup_method(self):
        self.agent = NonCreamlierAgent()

    def test_mandatory_all_required(self):
        """NCL requires BOTH income proof AND caste certificate — not just one."""
        docs = [
            {"document_type": "AADHAAR"},
            {"document_type": "VOTER ID CARD"},
            {"document_type": "INCOME PROOF"},
            # Missing: CASTE CERTIFICATE
        ]
        result = self.agent._build_document_checklist(docs)
        # Caste certificate is mandatory — should be missing
        caste_items = [i for i in result.checklist if "caste" in i["document_name"].lower()]
        assert any(i["status"] == "MISSING" for i in caste_items)
