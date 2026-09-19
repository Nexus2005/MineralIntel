"""Application settings.

Loaded from environment variables and an optional local `.env` file.
Never hardcode secrets here - `.env` is gitignored.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    # DeepSeek is OpenAI-compatible. base_url: https://api.deepseek.com
    llm_provider: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
