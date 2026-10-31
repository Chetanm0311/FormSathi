"""LLM factory — returns the configured language model.

Supports:
  - llm_provider=ollama  → ChatOllama (local, no API key needed)
  - llm_provider=openai  → ChatOpenAI (requires OPENAI_API_KEY)

Usage:
    from app.core.llm import get_llm
    llm = get_llm(temperature=0.2)
"""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import settings
from app.core.logging import logger


def get_llm(temperature: float = 0.2) -> BaseChatModel:
    """Return the configured LLM instance."""
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama  # noqa: PLC0415

        logger.info(
            "Using Ollama LLM: %s @ %s", settings.ollama_model, settings.ollama_base_url
        )
        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=temperature,
        )

    elif provider == "openai":
        from langchain_openai import ChatOpenAI  # noqa: PLC0415

        logger.info("Using OpenAI LLM: %s", settings.openai_model)
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
        )

    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER='{provider}'. Supported: 'ollama', 'openai'"
        )
