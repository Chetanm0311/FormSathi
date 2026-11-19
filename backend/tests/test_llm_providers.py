"""Tests for the LLM provider layer. The real SDKs are replaced by fakes that record how
they were called, so no network, API key or model is needed."""

import sys
import types

import pytest

from app.core.config import settings
from app.llm import LLMConfigError, get_llm, resolve_spec, supported_providers


class _Recorder:
    """Stands in for ChatOllama / ChatAnthropic / etc.: remembers its constructor kwargs."""

    def __init__(self, **kwargs):
        self.kwargs = kwargs


def _fake_sdk(monkeypatch, module: str, class_name: str):
    mod = types.ModuleType(module)
    setattr(mod, class_name, type(class_name, (_Recorder,), {}))
    monkeypatch.setitem(sys.modules, module, mod)


@pytest.fixture(autouse=True)
def _clean_settings(monkeypatch):
    """Every test starts from known settings and gets all four fake SDKs."""
    values = {
        "llm_provider": "ollama",
        "ollama_base_url": "http://ollama:11434",
        "ollama_model": "llama3.2:latest",
        "openai_api_key": "sk-real-looking-key",
        "openai_model": "gpt-4o",
        "anthropic_api_key": "sk-ant-test",
        "anthropic_model": "claude-sonnet-5-5",
        "bedrock_model_id": "my.bedrock.model-v1",
        "bedrock_region": "",
        "aws_region": "ap-south-1",
        "agent_llm_overrides": "",
    }
    for key, value in values.items():
        monkeypatch.setattr(settings, key, value, raising=False)
    _fake_sdk(monkeypatch, "langchain_ollama", "ChatOllama")
    _fake_sdk(monkeypatch, "langchain_openai", "ChatOpenAI")
    _fake_sdk(monkeypatch, "langchain_anthropic", "ChatAnthropic")
    _fake_sdk(monkeypatch, "langchain_aws", "ChatBedrockConverse")


def test_all_four_providers_are_registered():
    assert supported_providers() == ["anthropic", "bedrock", "ollama", "openai"]


def test_default_is_ollama():
    llm = get_llm(temperature=0.3)
    assert type(llm).__name__ == "ChatOllama"
    assert llm.kwargs == {
        "model": "llama3.2:latest",
        "base_url": "http://ollama:11434",
        "temperature": 0.3,
    }


def test_anthropic_gets_key_model_and_token_limit(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    llm = get_llm()
    assert type(llm).__name__ == "ChatAnthropic"
    assert llm.kwargs["api_key"] == "sk-ant-test"
    assert llm.kwargs["model"] == "claude-sonnet-5-5"
    assert llm.kwargs["max_tokens"] == 1024


def test_claude_is_an_alias_for_anthropic(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "Claude")  # case-insensitive too
    assert type(get_llm()).__name__ == "ChatAnthropic"


def test_bedrock_falls_back_to_the_aws_region(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "bedrock")
    llm = get_llm()
    assert type(llm).__name__ == "ChatBedrockConverse"
    assert llm.kwargs["model"] == "my.bedrock.model-v1"
    assert llm.kwargs["region_name"] == "ap-south-1"


def test_bedrock_region_setting_wins(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "bedrock")
    monkeypatch.setattr(settings, "bedrock_region", "us-east-1")
    assert get_llm().kwargs["region_name"] == "us-east-1"


def test_openai(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    llm = get_llm()
    assert type(llm).__name__ == "ChatOpenAI"
    assert llm.kwargs["model"] == "gpt-4o"


# ── per-agent overrides ───────────────────────────────────────────────────────


def test_agent_override_changes_provider_and_model(monkeypatch):
    monkeypatch.setattr(
        settings,
        "agent_llm_overrides",
        '{"admin_review": {"provider": "claude", "model": "claude-haiku-5-5"}}',
    )
    admin = get_llm(agent="admin_review")
    assert type(admin).__name__ == "ChatAnthropic"
    assert admin.kwargs["model"] == "claude-haiku-5-5"


def test_other_agents_keep_the_default(monkeypatch):
    monkeypatch.setattr(
        settings, "agent_llm_overrides", '{"admin_review": {"provider": "anthropic"}}'
    )
    assert type(get_llm(agent="chat_assistant")).__name__ == "ChatOllama"
    assert type(get_llm()).__name__ == "ChatOllama"


def test_override_without_model_uses_that_providers_own_default(monkeypatch):
    monkeypatch.setattr(settings, "agent_llm_overrides", '{"x": {"provider": "anthropic"}}')
    assert resolve_spec("x").model is None
    assert get_llm(agent="x").kwargs["model"] == "claude-sonnet-5-5"


@pytest.mark.parametrize("raw", ["not json", "[1, 2]", '{"x": "ollama"}', '{"x": null}'])
def test_malformed_overrides_are_ignored_not_fatal(monkeypatch, raw):
    monkeypatch.setattr(settings, "agent_llm_overrides", raw)
    assert type(get_llm(agent="x")).__name__ == "ChatOllama"


# ── misconfiguration gives a clear error, not a crash deep inside an SDK ──────


def test_unknown_provider_lists_the_supported_ones(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    with pytest.raises(LLMConfigError) as exc:
        get_llm()
    assert "gemini" in str(exc.value)
    assert "anthropic, bedrock, ollama, openai" in str(exc.value)


def test_anthropic_without_a_key(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    with pytest.raises(LLMConfigError, match="ANTHROPIC_API_KEY"):
        get_llm()


@pytest.mark.parametrize("key", ["", "sk-no-key-needed-for-ollama", "sk-your-openai-api-key-here"])
def test_openai_placeholder_keys_are_rejected(monkeypatch, key):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", key)
    with pytest.raises(LLMConfigError, match="OPENAI_API_KEY"):
        get_llm()


def test_bedrock_without_a_model_id(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "bedrock")
    monkeypatch.setattr(settings, "bedrock_model_id", "")
    with pytest.raises(LLMConfigError, match="BEDROCK_MODEL_ID"):
        get_llm()


def test_missing_sdk_says_which_package_to_install(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setitem(sys.modules, "langchain_anthropic", None)  # makes the import fail
    with pytest.raises(LLMConfigError, match="langchain-anthropic"):
        get_llm()


def test_old_import_path_still_works():
    from app.core.llm import get_llm as legacy_get_llm

    assert legacy_get_llm is get_llm
