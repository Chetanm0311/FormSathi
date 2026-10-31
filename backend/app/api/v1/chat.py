"""Conversational chat endpoint.

Uses ConversationManager which:
- Maintains session state across turns (in-memory, keyed by session_id)
- Calls Ollama/OpenAI for natural conversation
- Runs deterministic eligibility checks when enough info is collected
- Asks ONE question at a time instead of blasting through the full workflow
"""

import uuid

from fastapi import APIRouter, Depends

from app.agents.conversation_manager import clear_session, process_message
from app.api.v1.dependencies import get_current_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest, current_user: User = Depends(get_current_user)):
    session_id = req.session_id or str(uuid.uuid4())

    result = await process_message(
        session_id=session_id,
        user_id=str(current_user.id),
        user_message=req.message,
        language=req.language,
    )

    return ChatResponse(**result)


@router.delete("/session/{session_id}", status_code=204)
async def reset_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
):
    """Clear a session — called when user clicks the reset button."""
    clear_session(session_id)
