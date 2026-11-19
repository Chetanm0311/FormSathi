"""Ollama: a local model, no API key. The default for development."""

from app.core.config import settings
from app.llm.base import LLMSpec, import_sdk, register


@register("ollama")
def build_ollama(spec: LLMSpec):
    sdk = import_sdk("langchain_ollama", "langchain-ollama")
    return sdk.ChatOllama(
        model=spec.model or settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=spec.temperature,
    )
