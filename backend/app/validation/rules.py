"""Loads the official rules for each certificate from app/knowledge_base/rules/*.json.

The rules are DATA, not code: eligibility conditions, the income ceiling, which documents
are required. Changing a rule means editing a JSON file, never an agent or a prompt.

Only the services listed below can be loaded. A service code comes from API requests, so it
is looked up in a fixed table and never used to build a file path.
"""

import json
from functools import lru_cache
from pathlib import Path

RULES_DIR = Path(__file__).resolve().parent.parent / "knowledge_base" / "rules"

_RULE_FILES = {
    "INCOME_CERT": "income_rules.json",
    "CASTE_CERT": "caste_rules.json",
    "NCL_CERT": "ncl_rules.json",
}

SERVICE_CODES = tuple(_RULE_FILES)


class UnknownServiceError(LookupError):
    """There are no rules for this service code."""


def normalize_service_code(service_code: str) -> str:
    return (service_code or "").strip().upper()


@lru_cache(maxsize=None)
def _read(filename: str) -> dict:
    return json.loads((RULES_DIR / filename).read_text(encoding="utf-8"))


def load_rules(service_code: str) -> dict:
    """The rules for one service. The returned dict is shared: treat it as read-only."""
    filename = _RULE_FILES.get(normalize_service_code(service_code))
    if filename is None:
        raise UnknownServiceError(
            f"No rules for service '{service_code}'. Supported: {', '.join(SERVICE_CODES)}"
        )
    return _read(filename)
