"""The LLM layer: one function, get_llm(), that every agent calls.

    from app.llm import get_llm
    llm = get_llm(temperature=0.3, agent="chat_assistant")

Which model answers is a configuration choice, never a code change:

  * LLM_PROVIDER picks the default for the whole app: ollama | openai | anthropic | bedrock.
  * AGENT_LLM_OVERRIDES lets a single agent use something else, e.g. a cheap local model for
    the chat and a stronger hosted one for the admin review.

Agents depend only on this function, so swapping Ollama for Claude or Bedrock touches no
agent code.
"""

import json
from typing import Optional

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import settings
from app.core.logging import logger
from app.llm import providers  # noqa: F401  (registers the built-in providers)
from app.llm.base import (
    DEFAULT_MAX_TOKENS,
    LLMConfigError,
    LLMSpec,
    build,
    supported_providers,
)

__all__ = ["get_llm", "resolve_spec", "supported_providers", "LLMConfigError", "LLMSpec"]


def _agent_overrides() -> dict:
    raw = (settings.agent_llm_overrides or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        logger.warning("AGENT_LLM_OVERRIDES is not valid JSON; ignoring it")
        return {}
    return data if isinstance(data, dict) else {}


def resolve_spec(
    agent: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> LLMSpec:
    """Work out which provider and model this agent should use."""
    override = _agent_overrides().get(agent) if agent else None
    if not isinstance(override, dict):
        override = {}
    provider = str(override.get("provider") or settings.llm_provider).strip().lower()
    model = override.get("model") or None
    return LLMSpec(
        provider=provider, model=model, temperature=temperature, max_tokens=max_tokens, agent=agent
    )


def get_llm(
    temperature: float = 0.2,
    agent: Optional[str] = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> BaseChatModel:
    """The chat model for this agent. Raises LLMConfigError if the provider isn't usable."""
    spec = resolve_spec(agent, temperature, max_tokens)
    logger.info("LLM for %s: %s %s", agent or "default", spec.provider, spec.model or "(default model)")
    return build(spec)
