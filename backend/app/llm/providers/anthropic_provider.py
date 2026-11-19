"""Claude through Anthropic's own API. Also reachable as the provider name "claude"."""

from app.core.config import settings
from app.llm.base import LLMConfigError, LLMSpec, import_sdk, register


@register("anthropic")
def build_anthropic(spec: LLMSpec):
    key = (settings.anthropic_api_key or "").strip()
    if not key:
        raise LLMConfigError("The Anthropic provider needs ANTHROPIC_API_KEY.")
    sdk = import_sdk("langchain_anthropic", "langchain-anthropic")
    return sdk.ChatAnthropic(
        model=spec.model or settings.anthropic_model,
        api_key=key,
        temperature=spec.temperature,
        max_tokens=spec.max_tokens,
    )
