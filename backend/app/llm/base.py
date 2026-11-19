"""Provider registry: the one place that knows how to turn a provider name into a chat model.

Every provider is a small builder function registered under its name. Adding a provider
means adding one file in app/llm/providers/ and importing it in providers/__init__.py;
nothing else in the app changes.
"""

import importlib
from dataclasses import dataclass
from typing import Any, Callable, Optional

from langchain_core.language_models.chat_models import BaseChatModel

DEFAULT_MAX_TOKENS = 1024


class LLMConfigError(RuntimeError):
    """The chosen provider can't be used: unknown, SDK not installed, or missing settings."""


@dataclass(frozen=True)
class LLMSpec:
    """What to build: resolved from the global settings plus any per-agent override."""

    provider: str
    model: Optional[str] = None  # None -> the provider's default model from settings
    temperature: float = 0.2
    max_tokens: int = DEFAULT_MAX_TOKENS
    agent: Optional[str] = None


Builder = Callable[[LLMSpec], BaseChatModel]

_REGISTRY: dict[str, Builder] = {}
_ALIASES = {"claude": "anthropic", "aws": "bedrock", "aws_bedrock": "bedrock"}


def register(name: str) -> Callable[[Builder], Builder]:
    def decorator(builder: Builder) -> Builder:
        _REGISTRY[name] = builder
        return builder

    return decorator


def supported_providers() -> list[str]:
    return sorted(_REGISTRY)


def build(spec: LLMSpec) -> BaseChatModel:
    name = _ALIASES.get(spec.provider, spec.provider)
    builder = _REGISTRY.get(name)
    if builder is None:
        raise LLMConfigError(
            f"Unknown LLM provider '{spec.provider}'. Supported: {', '.join(supported_providers())} "
            "(set LLM_PROVIDER, or the provider in AGENT_LLM_OVERRIDES)."
        )
    return builder(spec)


def import_sdk(module: str, pip_name: str) -> Any:
    """Import a provider's SDK lazily, with an actionable error if it isn't installed."""
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise LLMConfigError(
            f"This LLM provider needs the '{pip_name}' package. Add it to requirements.txt "
            "and rebuild the backend image (docker compose up --build backend)."
        ) from exc
