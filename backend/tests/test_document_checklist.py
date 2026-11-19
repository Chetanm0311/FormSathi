"""Unit tests for document checklist validation (app.validation.checklist)."""

from app.validation.checklist import build_document_checklist


class TestIncomeDocumentChecklist:
    def test_complete_when_all_groups_covered(self):
        # Document types are matched after normalising case and underscores.
        docs = [
            {"document_type": "AADHAAR CARD"},  # matches "Aadhaar Card" in identity options
            {"document_type": "RATION CARD"},  # matches "Ration Card" in address options
            {"document_type": "INCOME TAX STATEMENT LETTER"},  # matches income proof
        ]
        result = build_document_checklist("INCOME_CERT", docs)
        assert result.is_complete

    def test_incomplete_missing_income_proof(self):
        docs = [
            {"document_type": "AADHAAR_CARD"},
            {"document_type": "VOTER_ID"},
        ]
        result = build_document_checklist("INCOME_CERT", docs)
        assert not result.is_complete
        assert result.missing_count >= 1

    def test_empty_docs_all_missing(self):
        result = build_document_checklist("INCOME_CERT", [])
        assert not result.is_complete
        assert result.missing_count == 3  # identity + address + income

    def test_rows_use_the_labels_from_the_rules(self):
        names = [i["document_name"] for i in build_document_checklist("INCOME_CERT", []).checklist]
        assert names == [
            "Proof of Identity (any one)",
            "Proof of Address (any one)",
            "Proof of Income (any one)",
        ]

    def test_a_document_without_a_type_satisfies_nothing(self):
        result = build_document_checklist("INCOME_CERT", [{"document_type": ""}, {}])
        assert result.missing_count == 3


class TestCasteDocumentChecklist:
    def test_supporting_documents_row_is_labelled(self):
        names = [i["document_name"] for i in build_document_checklist("CASTE_CERT", []).checklist]
        assert names[-1] == "Supporting Caste Documents (any one)"


class TestNCLDocumentChecklist:
    def test_mandatory_all_required(self):
        """NCL requires BOTH income proof AND caste certificate — not just one."""
        docs = [
            {"document_type": "AADHAAR"},
            {"document_type": "VOTER ID CARD"},
            {"document_type": "INCOME PROOF"},
            # Missing: CASTE CERTIFICATE
        ]
        result = build_document_checklist("NCL_CERT", docs)
        # Caste certificate is mandatory — should be missing
        caste_items = [i for i in result.checklist if "caste" in i["document_name"].lower()]
        assert any(i["status"] == "MISSING" for i in caste_items)

    def test_each_mandatory_document_is_its_own_row(self):
        result = build_document_checklist("NCL_CERT", [])
        mandatory = [i for i in result.checklist if i["requirement_type"] == "mandatory_documents"]
        assert [i["document_name"] for i in mandatory] == ["Income Proof", "Caste Certificate"]
