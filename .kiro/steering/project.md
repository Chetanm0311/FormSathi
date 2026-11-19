# FormSathi: Project steering

FormSathi helps Maharashtra citizens prepare Income, Caste and Non-Creamy Layer certificate
applications through a multilingual chat, then routes them to the (simulated) Aaple Sarkar portal.

**Hackathon:** Kiroween 2026, category Frankenstein.

The rest of the steering is split by topic. Read the one that matches the work:

| File | Covers | Loaded |
|---|---|---|
| `product.md` | What it does, who uses it, product rules, what isn't built | Always |
| `tech.md` | Stack, configuration, commands, conventions | Always |
| `structure.md` | Folder layout and where new code goes | Always |
| `agents.md` | Agents, orchestrator, prompts, the agents-versus-validators rule | When working on agents |
| `llm-providers.md` | Ollama, OpenAI, Anthropic, Bedrock and per-agent overrides | When changing providers |
| `api.md` | Auth, errors, route list | When editing `backend/app/api/**` |

## File storage

The database stores only a storage reference, never file bytes. The interface is
`app/storage/base.py`:

```python
class StorageBackend(ABC):
    async def upload(self, file_data: BytesIO, filename: str, content_type: str) -> str
    async def get_signed_url(self, storage_reference: str, expiry_seconds: int = 900) -> str
    async def delete(self, storage_reference: str) -> None
```

`STORAGE_BACKEND` picks `local_storage.py` (dev) or `s3_storage.py`. References look like
`local://...` or `s3://bucket/key`. No application code changes when you switch.

## Standing rules

- Eligibility, document checks and form mapping are deterministic code in `app/validation/`.
- Certificate rules come from `app/knowledge_base/rules/*.json`. Never put them in a prompt.
- Every LLM reply has a scripted fallback.
- Mock or simulated government output is labelled simulated.

## Source requirements for each certificate

#[[file:../governement_service_required_document_mapping/income_certificate_requirement.md]]
#[[file:../governement_service_required_document_mapping/caste_certificate_requirement.md]]
#[[file:../governement_service_required_document_mapping/non_creamiliar_requirement.md]]
