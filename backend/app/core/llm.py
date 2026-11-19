"""Backwards-compatible import path. The LLM layer now lives in app.llm.

Existing code that does `from app.core.llm import get_llm` keeps working; new code should
import from `app.llm` and pass `agent="<agent_name>"` so per-agent overrides apply.
"""

from app.llm import LLMConfigError, get_llm, supported_providers  # noqa: F401

__all__ = ["get_llm", "LLMConfigError", "supported_providers"]
