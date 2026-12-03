"""Application configuration loaded from environment variables."""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# libpq-only query parameters that asyncpg rejects (Neon and other hosts add them).
_LIBPQ_ONLY_PARAMS = {"sslmode", "channel_binding", "connect_timeout", "pgbouncer"}


def _with_driver(url: str, driver: str) -> str:
    """Normalise a Postgres URL to a SQLAlchemy URL for the given driver.

    Accepts the plain ``postgres://`` / ``postgresql://`` form that hosts such as Neon hand out.
    For asyncpg, libpq-only query parameters are dropped and ``sslmode`` becomes ``ssl``.
    """
    url = url.strip().strip('"').strip("'")
    parts = urlsplit(url)
    scheme = parts.scheme.split("+", 1)[0]
    if scheme not in ("postgres", "postgresql"):
        return url  # not Postgres (e.g. sqlite in tests): leave it alone
    query = parse_qsl(parts.query, keep_blank_values=True)
    if driver == "asyncpg":
        sslmode = dict(query).get("sslmode")
        query = [(k, v) for k, v in query if k not in _LIBPQ_ONLY_PARAMS]
        if sslmode and sslmode != "disable" and not any(k == "ssl" for k, _ in query):
            query.append(("ssl", "require"))
    else:  # libpq (psycopg2) knows sslmode, not asyncpg's ssl
        ssl = dict(query).get("ssl")
        query = [(k, v) for k, v in query if k != "ssl"]
        if ssl and not any(k == "sslmode" for k, _ in query):
            query.append(("sslmode", ssl))
    return urlunsplit((f"postgresql+{driver}", parts.netloc, parts.path, urlencode(query), ""))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    app_env: str = "development"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60
    app_name: str = "FormSathi"
    api_prefix: str = "/api/v1"
    # Browser origins allowed to call the API directly, comma separated. Only needed when the
    # frontend calls the backend across origins (VITE_API_URL set). Behind a Vercel rewrite or
    # the Vite dev proxy the browser sees one origin and CORS is not involved.
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Database
    database_url: str = "postgresql+asyncpg://formsathi:formsathi@localhost:5432/formsathi"
    database_url_sync: str = "postgresql+psycopg2://formsathi:formsathi@localhost:5432/formsathi"

    # ── LLM Provider ──────────────────────────────────────────────────────
    # One default provider for every agent. Supported: ollama | openai | anthropic | bedrock
    # ("claude" is accepted as an alias for anthropic). Individual agents can use a different
    # provider/model through AGENT_LLM_OVERRIDES (see below).
    llm_provider: str = "ollama"

    # Ollama (used when llm_provider=ollama)
    # Inside Docker on macOS, host.docker.internal resolves to the host machine.
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "llama3.2:latest"

    # OpenAI (used when llm_provider=openai)
    openai_api_key: str = "sk-no-key-needed-for-ollama"
    openai_model: str = "gpt-4o"

    # Claude through Anthropic's own API (used when llm_provider=anthropic)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"

    # Claude (or another model) on AWS Bedrock (used when llm_provider=bedrock).
    # Credentials come from the standard AWS chain: an IAM role in production, or the
    # AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY variables below for local development.
    # BEDROCK_MODEL_ID must be a model or inference profile enabled in YOUR AWS account.
    bedrock_model_id: str = ""
    bedrock_region: str = ""  # empty -> AWS_REGION

    # Per-agent choice of provider/model, as a JSON object keyed by agent name, e.g.
    #   {"chat_assistant": {"provider": "ollama"},
    #    "admin_review": {"provider": "anthropic", "model": "claude-sonnet-5-5"}}
    # Agents not listed use LLM_PROVIDER. Leave empty to use one provider everywhere.
    agent_llm_overrides: str = ""

    # Admin account, created/updated at startup. Empty = no admin is seeded.
    # In development only, a demo admin is used if these are left unset (see main.py).
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "FormSathi Admin"

    # Government portal integration
    # "mock"       -> simulated portal: the application is stored in our DB and clearly
    #                 labelled SIMULATED_* (hackathon / demo mode).
    # "authorized" -> real government API (needs official credentials; not implemented yet).
    gov_portal_mode: str = "mock"  # "mock" | "authorized"

    # Storage
    storage_backend: str = "local"  # "local" | "s3"
    storage_local_path: str = "./uploads"
    max_upload_mb: int = 10

    # S3 (only needed when STORAGE_BACKEND=s3)
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-south-1"
    s3_bucket_name: str = "formsathi-documents"
    s3_signed_url_expiry_seconds: int = 900

    # Logging
    log_level: str = "INFO"

    @field_validator("database_url", mode="after")
    @classmethod
    def _async_db_url(cls, v: str) -> str:
        return _with_driver(v, "asyncpg")

    @field_validator("database_url_sync", mode="after")
    @classmethod
    def _sync_db_url(cls, v: str) -> str:
        return _with_driver(v, "psycopg2")

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS_ORIGINS as a clean list (no blanks, no trailing slashes)."""
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
