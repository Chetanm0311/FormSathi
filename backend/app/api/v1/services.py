"""Government services catalogue endpoints."""

import json
import os
from typing import Any

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/services", tags=["services"])

_RULES_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "knowledge_base", "rules"
)


def _load_all_rules() -> list[dict]:
    services = []
    for fname in ("income_rules.json", "caste_rules.json", "ncl_rules.json"):
        path = os.path.join(_RULES_DIR, fname)
        if os.path.exists(path):
            with open(path) as f:
                services.append(json.load(f))
    return services


@router.get("")
async def list_services() -> list[dict[str, Any]]:
    """Return summary of all supported certificate services."""
    all_rules = _load_all_rules()
    return [
        {
            "service_code": r["service_code"],
            "service_name": r["service_name"],
            "department": r["department"],
            "time_limit_days": r.get("time_limit_days"),
            "designated_officer": r.get("designated_officer"),
        }
        for r in all_rules
    ]


@router.get("/{service_code}")
async def get_service(service_code: str) -> dict[str, Any]:
    """Return full details including document requirements for a service."""
    all_rules = _load_all_rules()
    for r in all_rules:
        if r["service_code"].lower() == service_code.lower():
            return r
    raise HTTPException(status_code=404, detail=f"Service '{service_code}' not found")
