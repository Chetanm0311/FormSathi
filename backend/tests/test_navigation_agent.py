"""Unit tests for service detection (deterministic keyword matching, used by the chat)."""

import pytest

from app.validation.models import CertificateType
from app.validation.service_detection import detect_certificate_type


class TestServiceDetection:
    def test_detects_income_english(self):
        assert detect_certificate_type("I need an income certificate") == CertificateType.INCOME_CERT

    def test_detects_caste_english(self):
        assert detect_certificate_type("I want a caste certificate") == CertificateType.CASTE_CERT

    def test_detects_ncl_abbreviation(self):
        assert detect_certificate_type("How to apply for NCL certificate?") == CertificateType.NCL_CERT

    def test_detects_ncl_full_name(self):
        assert detect_certificate_type("I need a non creamy layer certificate for college") == CertificateType.NCL_CERT

    def test_detects_caste_marathi(self):
        assert detect_certificate_type("मला जात प्रमाणपत्र हवे आहे") == CertificateType.CASTE_CERT

    def test_detects_income_marathi(self):
        assert detect_certificate_type("मला उत्पन्न प्रमाणपत्र हवे आहे") == CertificateType.INCOME_CERT

    def test_unknown_for_unrelated(self):
        assert detect_certificate_type("Hello, how are you?") == CertificateType.UNKNOWN

    def test_case_insensitive(self):
        assert detect_certificate_type("INCOME CERTIFICATE CHAHIYE") == CertificateType.INCOME_CERT
