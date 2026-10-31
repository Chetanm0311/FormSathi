"""Pytest configuration and shared fixtures."""

import pytest


@pytest.fixture
def maharashtra_profile_data():
    return {
        "name": "Test User",
        "state": "Maharashtra",
        "district": "Pune",
        "caste_category": "OBC",
        "caste_name": "Kunbi",
        "has_caste_certificate": True,
        "annual_family_income": 500000,
    }
