"""Importing this package registers every provider. To add one, create a *_provider.py file
that uses @register("name") and import it here."""

from app.llm.providers import (  # noqa: F401
    anthropic_provider,
    bedrock_provider,
    ollama_provider,
    openai_provider,
)
