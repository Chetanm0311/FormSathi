"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Application
    app_env: str = "development"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60
    app_name: str = "FormSathi"
    api_prefix: str = "/api/v1"

    # Database
    database_url: str = "postgresql+asyncpg://formsathi:formsathi@localhost:5432/formsathi"
    database_url_sync: str = "postgresql+psycopg2://formsathi:formsathi@localhost:5432/formsathi"

    # ── LLM Provider ──────────────────────────────────────────────────────
    # Set LLM_PROVIDER=ollama to use local Ollama, or LLM_PROVIDER=openai for OpenAI.
    llm_provider: str = "ollama"  # "ollama" | "openai"

    # Ollama (used when llm_provider=ollama)
    # Inside Docker on macOS, host.docker.internal resolves to the host machine.
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "llama3.2:latest"

    # OpenAI (used when llm_provider=openai)
    openai_api_key: str = "sk-no-key-needed-for-ollama"
    openai_model: str = "gpt-4o"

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


settings = Settings()
