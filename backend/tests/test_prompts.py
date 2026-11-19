"""Tests for the prompt loader and the prompt files shipped with the app."""

import pytest

from app.prompts import PromptError, load_prompt
from app.prompts import loader

CHAT_VARS = dict(
    language="English",
    task="Answer briefly.",
    session_context="Stage: COLLECTING",
    rules_context="Certificate: Income Certificate",
)


# ── The real prompt files ─────────────────────────────────────────────────────


def test_chat_assistant_prompt_renders_with_every_variable():
    text = load_prompt("chat_assistant/core.md", **CHAT_VARS)
    assert "Reply in English." in text
    assert "Answer briefly." in text
    assert "Stage: COLLECTING" in text
    assert "Certificate: Income Certificate" in text


def test_shared_guardrails_are_included():
    text = load_prompt("chat_assistant/core.md", **CHAT_VARS)
    assert "<guardrails>" in text
    assert "Never claim that anything has been submitted" in text
    assert "include:" not in text  # the include marker itself is gone


def test_nothing_unfilled_is_left_behind():
    text = load_prompt("chat_assistant/core.md", **CHAT_VARS)
    for name in CHAT_VARS:
        assert "{" + name + "}" not in text


def test_glossary_is_included_in_the_chat_and_navigation_prompts():
    chat = load_prompt("chat_assistant/core.md", **CHAT_VARS)
    nav = load_prompt("navigation_agent/core.md", portal_url="https://example.test/")
    for text in (chat, nav):
        assert "<glossary>" in text
        assert "Talathi" in text


def test_navigation_prompt_fills_in_the_portal_url():
    text = load_prompt("navigation_agent/core.md", portal_url="https://example.test/")
    assert "https://example.test/" in text
    assert "{portal_url}" not in text


def test_admin_review_prompt_loads_and_forbids_personal_data():
    text = load_prompt("admin_review/core.md")
    assert "officer" in text
    assert "personal data" in text


@pytest.mark.parametrize("task_file", ["greet", "intro", "answer"])
def test_task_prompts_load(task_file):
    assert load_prompt(f"chat_assistant/tasks/{task_file}.md")


# ── Loader behaviour ──────────────────────────────────────────────────────────


@pytest.fixture
def prompts_dir(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.setattr(loader, "PROMPTS_DIR", root)
    return root


def test_missing_variable_is_an_error_not_a_silent_gap(prompts_dir):
    (prompts_dir / "a.md").write_text("Hello {name}, you are {role}.")
    with pytest.raises(PromptError, match="role"):
        load_prompt("a.md", name="Asha")


def test_values_containing_braces_are_not_expanded_again(prompts_dir):
    """Text a user typed must never be treated as a placeholder."""
    (prompts_dir / "a.md").write_text("User said: {msg}. Rules: {rules}.")
    out = load_prompt("a.md", msg="please use {rules}", rules="R1")
    assert out == "User said: please use {rules}. Rules: R1."


def test_literal_json_braces_are_left_alone(prompts_dir):
    (prompts_dir / "a.md").write_text('Answer as {"ok": true} for {who}.')
    assert load_prompt("a.md", who="admin") == 'Answer as {"ok": true} for admin.'


def test_includes_nest(prompts_dir):
    (prompts_dir / "top.md").write_text("A\n<!-- include: mid.md -->\nD")
    (prompts_dir / "mid.md").write_text("B\n<!-- include: leaf.md -->")
    (prompts_dir / "leaf.md").write_text("C")
    assert load_prompt("top.md") == "A\nB\nC\nD"


def test_circular_includes_are_detected(prompts_dir):
    (prompts_dir / "a.md").write_text("<!-- include: b.md -->")
    (prompts_dir / "b.md").write_text("<!-- include: a.md -->")
    with pytest.raises(PromptError, match="Circular"):
        load_prompt("a.md")


def test_missing_file(prompts_dir):
    with pytest.raises(PromptError, match="not found"):
        load_prompt("nope.md")


@pytest.mark.parametrize("path", ["../secrets.md", "../../etc/passwd", "/etc/passwd", "core.txt"])
def test_cannot_read_outside_the_prompts_folder_or_non_markdown(prompts_dir, path):
    (prompts_dir / "core.txt").write_text("x")
    with pytest.raises(PromptError):
        load_prompt(path)
