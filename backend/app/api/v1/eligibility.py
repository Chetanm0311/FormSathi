"""Eligibility check endpoint.

The answer comes from the deterministic rules engine in app.validation.eligibility; no agent
or LLM is involved, so the same input always gives the same outcome.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.v1.dependencies import get_current_user
from app.models.user import User
from app.schemas.eligibility import EligibilityCheckRequest, EligibilityResult
from app.validation.eligibility import evaluate_eligibility
from app.validation.models import UserProfile
from app.validation.rules import UnknownServiceError, load_rules

router = APIRouter(prefix="/eligibility", tags=["eligibility"])


@router.post("/check", response_model=EligibilityResult)
async def check_eligibility(
    req: EligibilityCheckRequest,
    current_user: User = Depends(get_current_user),
):
    try:
        load_rules(req.service_code)
    except UnknownServiceError:
        raise HTTPException(status_code=404, detail=f"Service '{req.service_code}' not supported")

    profile = UserProfile(**req.user_data)
    result = evaluate_eligibility(req.service_code, profile)

    return EligibilityResult(
        service_code=req.service_code,
        outcome=result.outcome,
        conditions=[c.model_dump() for c in result.conditions],
        explanation=result.explanation,
        missing_information=result.missing_information,
        evaluated_by="RULES_ENGINE",
    )
