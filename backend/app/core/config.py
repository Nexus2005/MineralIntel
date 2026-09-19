"""Application settings.

Loaded from environment variables and an optional local `.env` file.
Never hardcode secrets here - `.env` is gitignored.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py -> core -> app -> backend -> <repo root>
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_env: str = "development"

    # PostgreSQL (psycopg 3 driver)
    database_url: str = (
        "postgresql+psycopg://mineralintel:CHANGE_ME@localhost:5432/mineralintel"
    )

    # Comma-separated list of allowed browser origins
    cors_origins: str = "http://localhost:3000"

    # ---- External evidence sources ----
    # Verified 2026-09-19: OpenAlex now requires a (free) API key for usable
    # quota; the legacy `mailto` polite pool was replaced in February 2026.
    # Free key: https://openalex.org/settings/api
    openalex_api_key: str = ""
    contact_email: str = ""

    # ---- LLM provider (optional layer; the app must work without it) ----
    # OpenAI-compatible chat-completions endpoint. Verified 2026-09-19 via live
    # GET /v1/models with a thk_live_ key:
    #   base_url = https://tokenharbor.ai/v1   (tokenharbor.COM is a PARKED DOMAIN)
    #   model    = deepseek-v4.1-flash:free    (":free" ids never charge the balance)
    # If the endpoint is unreachable, the assistant degrades to an honest
    # 'ai_unavailable' response and the rest of the app is unaffected.
    llm_provider: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 45.0

    # Resolve .env by absolute path. A bare ".env" would be looked up relative to
    # the process working directory, so `uvicorn` started from backend/ would
    # silently ignore the repo-root .env file. Later entries take precedence.
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        extra="ignore",
    )


settings = Settings()
