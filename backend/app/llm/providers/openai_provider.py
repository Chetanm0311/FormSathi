"""OpenAI."""

from app.core.config import settings
from app.llm.base import LLMConfigError, LLMSpec, import_sdk, register

# Values that mean "no real key was set" (the default is a placeholder for Ollama users).
_PLACEHOLDER_PREFIXES = ("sk-no-key", "sk-your")


@register("openai")
def build_openai(spec: LLMSpec):
    key = (settings.openai_api_key or "").strip()
    if not key or key.startswith(_PLACEHOLDER_PREFIXES):
        raise LLMConfigError("The OpenAI provider needs a real OPENAI_API_KEY.")
    sdk = import_sdk("langchain_openai", "langchain-openai")
    return sdk.ChatOpenAI(
        model=spec.model or settings.openai_model,
        api_key=key,
        temperature=spec.temperature,
        max_tokens=spec.max_tokens,
    )
