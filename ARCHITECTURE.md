# FormSathi architecture

One rule drives the backend: **agents advise, validators decide.**

- **Validators** (`app/validation`) are deterministic. They decide facts: is this applicant
  eligible, is the checklist complete, does the name on the ID match, which certificate was
  asked for. Same input, same answer.
- **Agents** (`app/agents`) do the fuzzy work around those decisions: read messy input,
  write friendly sentences in the citizen's language, summarise findings for an officer.
  An agent can never overrule a validator.

## Layout

```
backend/app/
  api/v1/                 HTTP endpoints (thin: auth, parse request, call the layers below)
  agents/                 one folder per agent
    chat_assistant/         the guided conversation (server-controlled state machine + LLM lead-in)
    document_verification_agent/   OCR a document, let the validator judge it, explain the result
    admin_review_agent/     words the admin findings the validators produced
    navigation_agent/       service discovery and portal guidance (LangGraph node)
    certificate_agent/      one workflow for Income, Caste and NCL (LangGraph nodes)
    orchestrator/           the LangGraph graph that routes between the agents
    state.py                LangGraph state (re-exports the plain models from validation)
  validation/             deterministic rules. NO LLM, DB, OCR, web or agent imports
    rules.py                loads knowledge_base/rules/*.json (fixed list of services)
    eligibility.py          rules engine: evaluates a service's eligibility_rules
    checklist.py            required documents vs what was uploaded
    form_mapping.py         profile + documents -> application draft
    identity.py             does an uploaded document belong to this applicant
    chat_input.py           typed answer -> clean value (or None), plus the fixed replies
    service_detection.py    which certificate is the citizen asking for
    admin_checks.py         admin review findings and the APPROVE / REJECT recommendation
    models.py               plain data types shared by the above
  llm/                    model providers: ollama | openai | anthropic (claude) | bedrock
  prompts/                prompts as Markdown files, one folder per agent, plus shared parts
    <agent>/core.md         the agent's role and rules
    <agent>/tasks/*.md      what to do this turn (chat_assistant)
    shared/guardrails.md    safety rules every chat prompt includes
    shared/glossary.md      Aaple Sarkar / revenue-office terms, in plain words
  services/               database-facing logic: applications, documents, review, certificates
  knowledge_base/rules/   official rules per certificate (JSON): eligibility, documents, officers
```

## How the two work together

| Flow | Agent does | Validator decides |
|---|---|---|
| Chat | writes a short friendly lead-in (`chat_assistant`) | which certificate (`service_detection`), how to read each answer (`chat_input`), which question is next, eligibility, completeness |
| Document upload | OCR reads the file, words the result (`document_verification_agent`) | `validation/identity.py`: VERIFIED / NEEDS_REVIEW / MISMATCH |
| Eligibility API | nothing (no agent, no LLM) | `validation/eligibility.py` |
| Document checklist | nothing | `validation/checklist.py`, used by the chat, the admin review and `/documents/validate` alike |
| Admin review | summarises the findings (`admin_review_agent`) | the checks and the APPROVE / REJECT / NEEDS_ATTENTION recommendation (`validation/admin_checks.py`) |

`tests/test_validation_boundary.py` fails the build if anything in `app/validation` imports an
LLM client, the database, OCR, the web framework or `app.agents`.

## Rules are data

Eligibility conditions, the NCL income ceiling and the required documents live in
`app/knowledge_base/rules/*.json`, not in Python or in a prompt. Each eligibility rule names a
field, an operator (`equals`, `not_empty`, `less_than_or_equal`) and a value, plus the wording
used for the result:

```json
{ "rule_id": "NCL_ELIG_003", "field": "annual_family_income",
  "operator": "less_than_or_equal", "value": 800000,
  "label": "Annual family income ≤ ₹{limit:,}",
  "fail_message": "Family income ₹{actual:,.0f} exceeds the NCL ceiling of ₹{limit:,}", ... }
```

Changing the ceiling is a one-line JSON edit. `tests/test_validation_rules.py` checks every
rules file is complete, so a bad edit fails a test, not a citizen's session.

## Privacy

Names, addresses, income and ID numbers are never put in a prompt. The chat sends the LLM only
which fields were collected, not their values. The admin review sends only check names and
PASS/WARN/FAIL. This matters most with hosted providers (Anthropic, Bedrock, OpenAI); keep it
that way when adding agents.

## Choosing the model (configuration only, no code change)

```bash
# everything on local Ollama (default)
LLM_PROVIDER=ollama

# everything on Claude via Anthropic's API
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=...

# everything on AWS Bedrock (IAM role, or AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY)
LLM_PROVIDER=bedrock
BEDROCK_MODEL_ID=<a model or inference profile enabled in your AWS account>

# mixed: cheap local chat, stronger hosted model for the admin review
LLM_PROVIDER=ollama
AGENT_LLM_OVERRIDES={"admin_review": {"provider": "anthropic"}}
```

Agent names you can override: `chat_assistant`, `admin_review`, `navigation`.
After changing `requirements.txt`, rebuild: `docker compose up --build backend`.

## Extending

- **New provider:** add `app/llm/providers/<name>_provider.py` using `@register("<name>")`,
  then import it in `providers/__init__.py`.
- **New agent:** create `app/agents/<agent_name>/` (`agent.py` + `__init__.py`), get its model with
  `get_llm(agent="<agent_name>")`, keep its prompt in `app/prompts/<agent_name>/core.md`, and put
  any decision it relies on in `app/validation`.
- **New certificate (e.g. Domicile):** add `knowledge_base/rules/<name>_rules.json` (eligibility
  rules, required documents, labels), register it in `validation/rules.py`, add its form fields
  in `validation/form_mapping.py` and its questions in `validation/chat_input.py`. No new agent
  class is needed: `CertificateAgent` runs any registered service.
- **New prompt text:** edit the `.md` file. Shared parts are pulled in with
  `<!-- include: shared/guardrails.md -->`.

## Not migrated yet

- Chat sessions live in server memory (a restart ends open conversations).
- The reply copy in `validation/chat_input.py` (English / Hindi / Marathi) sits next to the
  answer parsers; it could move to its own module.
- The LangGraph `orchestrator` is kept in step with the agents but is not called by the API;
  the chat runs through `chat_assistant`.
