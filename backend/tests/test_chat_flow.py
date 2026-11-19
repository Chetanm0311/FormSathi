"""Tests for the guided chat: answer parsers and the conversation state machine.

No database, network or LLM is needed — the LLM lead-in is stubbed out, so every reply
here comes from the deterministic flow.
"""

import pytest

from app.agents.chat_assistant import conversation as cm
from app.validation.chat_input import (
    looks_like_question,
    parse_caste_category,
    parse_income,
    parse_state,
    parse_yes_no,
)


# ── Parsers ───────────────────────────────────────────────────────────────────


class TestParsers:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("5 lakh", 500000),
            ("4.5 lakhs", 450000),
            ("₹4,50,000", 450000),
            ("450000", 450000),
            ("५ लाख", 500000),
            ("9 lakh", 900000),
        ],
    )
    def test_income(self, text, expected):
        assert parse_income(text) == expected

    @pytest.mark.parametrize("text", ["5", "not sure", "what counts as income?"])
    def test_income_unclear_is_none(self, text):
        assert parse_income(text) is None

    @pytest.mark.parametrize(
        "text,expected",
        [("yes", True), ("haan", True), ("होय", True), ("no", False), ("nahi", False),
         ("नाही", False), ("I don't have one", False)],
    )
    def test_yes_no(self, text, expected):
        assert parse_yes_no(text) is expected

    def test_yes_no_unclear(self):
        assert parse_yes_no("maybe") is None

    def test_state(self):
        assert parse_state("Maharashtra") == "Maharashtra"
        assert parse_state("महाराष्ट्र") == "Maharashtra"
        assert parse_state("Goalpara, Assam") == "Assam"  # not "Goa"
        assert parse_state("blah") is None

    def test_category(self):
        assert parse_caste_category("OBC") == "OBC"
        assert parse_caste_category("VJ/NT") == "VJNT"
        assert parse_caste_category("street") is None  # 'st' inside a word

    def test_questions(self):
        assert looks_like_question("why do you need my name?")
        assert looks_like_question("क्या यह सुरक्षित है")
        assert not looks_like_question("Whitefield Road, Pune")


# ── Conversation flow ─────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Stub out all LLM calls so the deterministic flow can be tested without a model."""
    from app.agents.base import BaseAgent
    from app.agents.navigation_agent.agent import NavigationAgent

    async def _no_llm_say(self, *_args, fallback: str = "", **_kwargs) -> str:
        return fallback

    async def _always_apply(self, message: str) -> str:
        # In tests, any certificate mention is treated as an application intent.
        return "APPLY"

    monkeypatch.setattr(BaseAgent, "_llm_say", _no_llm_say)
    monkeypatch.setattr(NavigationAgent, "_classify_intent", _always_apply)
    cm._SESSIONS.clear()
    yield
    cm._SESSIONS.clear()


async def say(text, sid="s1"):
    return await cm.process_message(sid, "user-1", text, "en")


class TestIncomeCertificateFlow:
    async def test_full_journey_to_ready_to_submit(self):
        r = await say("I need an income certificate")
        assert r["stage"] == "COLLECTING"
        assert "state" in r["reply"].lower()

        await say("Maharashtra")
        await say("Pune")
        await say("Rahul Sharma")
        r = await say("Flat 4, MG Road, Pune 411001")

        assert r["stage"] == "AWAITING_DOCUMENTS"
        assert r["can_upload"] and not r["ready_to_submit"]
        assert [c["status"] for c in r["checklist"]] == ["MISSING"] * 3
        assert {f["key"] for f in r["collected"]} == {"state", "district", "name", "address"}

        session = cm.get_session("s1")
        for requested, expected in [
            ("Aadhaar Card", "Aadhaar Card"),
            ("ration card", "Ration Card"),  # case-insensitive, mapped to the official name
            ("Income tax statement letter", "Income tax statement letter"),
        ]:
            official = cm.resolve_document_type(session, requested)
            assert official == expected
            r = cm.register_document(
                session,
                {"document_id": f"d-{expected}", "document_type": official,
                 "filename": "x.pdf", "verification_status": "PENDING"},
            )

        assert r["stage"] == "READY_TO_SUBMIT" and r["ready_to_submit"]
        payload = cm.build_application_payload(session)
        assert payload["ready"] and payload["missing_fields"] == []
        assert len(payload["documents"]) == 3

    async def test_unknown_document_type_is_rejected(self):
        await say("income certificate")
        session = cm.get_session("s1")
        assert cm.resolve_document_type(session, "Library Card") is None

    async def test_removing_a_document_reopens_the_checklist(self):
        await say("income certificate")
        for a in ["Maharashtra", "Pune", "Rahul Sharma", "Flat 4, MG Road, Pune 411001"]:
            await say(a)
        session = cm.get_session("s1")
        # Register all 3 required groups: identity, address, income
        for dt in ["Aadhaar Card", "Ration Card", "Income tax statement letter"]:
            cm.register_document(session, {"document_id": dt, "document_type": dt,
                                           "filename": "x.pdf", "verification_status": "PENDING"})
        assert session["stage"] == "READY_TO_SUBMIT"

        # Remove the only income proof — that group becomes missing again
        r = cm.remove_document(session, "Income tax statement letter")
        assert r["stage"] == "AWAITING_DOCUMENTS" and not r["ready_to_submit"]
        assert cm.remove_document(session, "nope") is None


class TestAnsweringBehaviour:
    async def test_unreadable_answer_is_asked_again_not_stored(self):
        await say("income certificate")
        r = await say("blah")  # not a state
        assert "state" not in {f["key"] for f in r["collected"]}
        assert "couldn't recognise" in r["reply"]
        assert "Which state" in r["reply"]

    async def test_side_question_does_not_consume_the_field(self):
        await say("income certificate")
        await say("Maharashtra")
        r = await say("why do you need my district?")
        assert "district" not in {f["key"] for f in r["collected"]}
        assert "Which district" in r["reply"]  # asked again

    async def test_volunteered_details_are_picked_up(self):
        r = await say("I need an NCL certificate, my family income is 5 lakh and I live in Maharashtra")
        keys = {f["key"] for f in r["collected"]}
        assert {"state", "annual_family_income"} <= keys
        assert "caste certificate" in r["reply"].lower()  # next question

    async def test_other_state_in_a_sentence_is_not_assumed_maharashtra(self):
        r = await say("I need an income certificate for admission in Delhi University")
        assert "state" not in {f["key"] for f in r["collected"]}


class TestEligibility:
    async def test_ncl_over_income_limit_stops_early(self):
        await say("ncl certificate")
        await say("Maharashtra")
        await say("yes")
        r = await say("9 lakh")
        assert r["stage"] == "NOT_ELIGIBLE"
        assert not r["can_upload"]
        assert "exceeds" in r["reply"]

        # A dead-end conversation doesn't carry on collecting details.
        r = await say("my name is Rahul")
        assert r["stage"] == "NOT_ELIGIBLE"

    async def test_non_maharashtra_is_not_eligible(self):
        await say("income certificate")
        await say("Gujarat")
        r = await say("Surat")
        assert r["stage"] == "NOT_ELIGIBLE"


class TestSubmissionGuards:
    async def test_cannot_upload_before_choosing_a_certificate(self):
        await say("hello")
        session = cm.get_session("s1")
        assert cm.upload_block_reason(session) is not None

    async def test_submitted_session_is_closed(self):
        await say("income certificate")
        session = cm.get_session("s1")
        cm.mark_submitted(session, {
            "application_id": "a1", "external_application_id": "FS-MH-2026-TEST",
            "portal": "AapleSarkar_SIMULATOR", "status": "SIMULATED_SUCCESS",
            "message": "m", "is_simulated": True,
        })
        r = await say("anything")
        assert r["stage"] == "SUBMITTED" and "FS-MH-2026-TEST" in r["reply"]
        assert cm.upload_block_reason(session) is not None

    async def test_submit_lock_blocks_double_submit(self):
        await say("income certificate")
        session = cm.get_session("s1")
        assert cm.try_begin_submit(session) is True
        assert cm.try_begin_submit(session) is False
        cm.end_submit(session)
        assert cm.try_begin_submit(session) is True

    async def test_sessions_are_private_to_their_owner(self):
        await say("income certificate")
        assert cm.get_owned_session("s1", "user-1") is not None
        assert cm.get_owned_session("s1", "someone-else") is None


class TestLanguages:
    async def test_hindi_questions_and_marathi_answers(self):
        r = await cm.process_message("h1", "user-1", "मला जात प्रमाणपत्र हवे आहे", "mr")
        assert r["certificate_type"] == "CASTE_CERT"
        assert "राज्य" in r["reply"]  # Marathi state question

        r = await cm.process_message("h1", "user-1", "महाराष्ट्र", "mr")
        assert {"state"} <= {f["key"] for f in r["collected"]}
