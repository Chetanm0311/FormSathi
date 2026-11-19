"""A saved chat session must come back exactly as it was (refresh / server restart)."""

import json
import uuid
from datetime import datetime, timezone

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.agents.base import BaseAgent
from app.agents.chat_assistant import conversation as cm
from app.agents.navigation_agent.agent import NavigationAgent


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    async def _fallback(self, *_a, fallback: str = "", **_k) -> str:
        return fallback

    async def _apply(self, _m: str) -> str:
        return "APPLY"

    monkeypatch.setattr(BaseAgent, "_llm_say", _fallback)
    monkeypatch.setattr(NavigationAgent, "_classify_intent", _apply)
    cm._SESSIONS.clear()
    yield
    cm._SESSIONS.clear()


async def _partly_filled_session() -> dict:
    await cm.process_message("s1", "user-1", "I need an income certificate", "en")
    await cm.process_message("s1", "user-1", "Maharashtra", "en")
    await cm.process_message("s1", "user-1", "Pune", "en")
    return cm.get_session("s1")


async def test_export_is_plain_json_and_drops_runtime_only_fields():
    session = await _partly_filled_session()
    data = cm.export_session(session)

    json.dumps(data)  # must not raise
    assert "lc_messages" not in data and "submitting" not in data
    assert data["user_profile"] == {"state": "Maharashtra", "district": "Pune"}


async def test_session_survives_a_restart_and_the_conversation_continues():
    before = await _partly_filled_session()
    stored = cm.export_session(before)

    cm._SESSIONS.clear()  # the server restarted: memory is gone
    restored = cm.adopt_session(stored)

    assert restored["user_profile"] == before["user_profile"]
    assert restored["stage"] == before["stage"]
    assert cm.get_owned_session("s1", "user-1") is restored
    assert cm.get_owned_session("s1", "someone-else") is None
    assert cm.session_history(restored) == cm.session_history(before)
    # LangChain messages are rebuilt from the plain history
    assert isinstance(restored["lc_messages"][0], HumanMessage)
    assert any(isinstance(m, AIMessage) for m in restored["lc_messages"])

    # ...and it carries on from where it was: the next answer is the name, not a restart.
    r = await cm.process_message("s1", "user-1", "Rahul Sharma", "en")
    assert {"state", "district", "name"} <= {f["key"] for f in r["collected"]}


async def test_a_stuck_submit_lock_is_cleared_on_reload():
    session = await _partly_filled_session()
    session["submitting"] = True  # the process died mid-submit
    restored = cm.adopt_session(cm.export_session(session))
    assert restored["submitting"] is False


async def test_submission_receipt_with_uuid_and_datetime_is_storable():
    session = await _partly_filled_session()
    session["submission"] = {
        "application_id": uuid.uuid4(),
        "external_application_id": "FS-MH-2026-TEST",
        "submitted_at": datetime.now(timezone.utc),
        "is_simulated": True,
    }
    data = cm.export_session(session)
    assert isinstance(data["submission"]["application_id"], str)
    json.dumps(data)
