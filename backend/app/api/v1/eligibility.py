"""Eligibility check endpoint."""

from fastapi import APIRouter, Depends

from app.agents.caste_cert_agent import CasteCertAgent
from app.agents.income_cert_agent import IncomeCertAgent
from app.agents.non_creamiliar_agent import NonCreamlierAgent
from app.agents.state import UserProfile
from app.api.v1.dependencies import get_current_user
from app.models.user import User
from app.schemas.eligibility import EligibilityCheckRequest, EligibilityResult

router = APIRouter(prefix="/eligibility", tags=["eligibility"])

_AGENTS = {
    "INCOME_CERT": IncomeCertAgent(),
    "CASTE_CERT": CasteCertAgent(),
    "NCL_CERT": NonCreamlierAgent(),
}


@router.post("/check", response_model=EligibilityResult)
async def check_eligibility(
    req: EligibilityCheckRequest,
    current_user: User = Depends(get_current_user),
):
    agent = _AGENTS.get(req.service_code.upper())
    if not agent:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Service '{req.service_code}' not supported")

    profile = UserProfile(**req.user_data)
    result = agent._evaluate_eligibility(profile)

    return EligibilityResult(
        service_code=req.service_code,
        outcome=result.outcome,
        conditions=[c.model_dump() for c in result.conditions],
        explanation=result.explanation,
        missing_information=result.missing_information,
        evaluated_by="RULES_ENGINE",
    )
