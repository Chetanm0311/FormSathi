---
inclusion: auto
name: llm-providers
description: Activated when adding or switching an LLM provider (Ollama, OpenAI, Anthropic, Bedrock) or changing model config
---

# Pluggable LLM providers

All model access goes through `get_llm(agent="<name>")` in `app/llm/`. Agents never import a
provider SDK.

| Provider | `LLM_PROVIDER` | Needs |
|---|---|---|
| Ollama (default, local) | `ollama` | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Anthropic / Claude | `anthropic` or `claude` | `ANTHROPIC_API_KEY` |
| Amazon Bedrock | `bedrock` | `BEDROCK_MODEL_ID` + AWS credentials (boto3 chain) |

Per-agent override, no code change:

```
AGENT_LLM_OVERRIDES={"navigation":{"provider":"ollama"},"admin_review":{"provider":"bedrock","model":"<model id>"}}
```

Agent keys: `navigation`, `certificate`, `admin_review`.

## Adding a provider

1. Add `app/llm/providers/<name>_provider.py` with a builder decorated by `@register("<name>")`.
2. Import it in `app/llm/providers/__init__.py`.
3. Add its settings to `app/core/config.py` and `.env.example`.

## Privacy

Hosted providers (OpenAI, Anthropic, Bedrock) receive whatever is in the prompt. Keep names,
addresses, income figures and ID numbers out of prompts. The document verification agent uses
no LLM for this reason.
