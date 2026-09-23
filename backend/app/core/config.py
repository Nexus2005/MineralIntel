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

    # ---- arXiv (open access; no key, but a 3s delay + contact email are required) ----
    # Terms of Use: https://info.arxiv.org/help/api/tou.html
    arxiv_request_interval_seconds: float = 3.0
    arxiv_categories: str = "cond-mat.mtrl-sci,physics.app-ph,physics.geo-ph,cs.CE"

    # ---- Semantic Scholar (key travels in the x-api-key header) ----
    # Approved quota: 1 request/second cumulative across all endpoints.
    semantic_scholar_api_key: str = ""
    semantic_scholar_request_interval_seconds: float = 1.1

    # ---- CORDIS (EU research framework projects; authentication key required) ----
    cordis_api_key: str = ""

    # ---- data.gov.in (Government of India open data; one key, many resource ids) ----
    data_gov_in_api_key: str = ""
    data_gov_in_resources: str = ""

    # ---- Kaggle (datasets catalogue; token or ~/.kaggle/access_token) ----
    kaggle_api_token: str = ""
    kaggle_username: str = ""

    # ---- Lens.org Patents (token-authenticated; see docs/DATA_SOURCES.md #7) ----
    # POST https://api.lens.org/patent/search with `Authorization: Bearer <token>`.
    # Verified live 2026-09-22 with the project's trial token: 10 requests/minute
    # and 1,000 requests (100,000 records) per month, so the connector throttles
    # to one request every 6.5 seconds by default.
    lens_api_token: str = ""
    lens_request_interval_seconds: float = 6.5

    # ---- EPO Open Patent Services (OPS) ----
    # OAuth2 client-credentials, NOT a static key: both halves are required, and
    # the connector exchanges them for a ~20-minute bearer token (verified
    # 2026-09-22). Search returns references only, so each record also costs one
    # bibliographic call — a run of N records is 1 + N requests, hence the
    # deliberately small default page size.
    epo_ops_consumer_key: str = ""
    epo_ops_consumer_secret: str = ""
    epo_ops_request_interval_seconds: float = 1.0
    epo_ops_page_size: int = 25


    # ---- Supabase (PostgreSQL pooler + Storage for CMS media) ----
    supabase_url: str = ""
    supabase_secret_key: str = ""
    # Public bucket that holds every admin-uploaded logo / video / image.
    media_bucket: str = "media"

    # ---- Intelligent Layer (standalone historical/agent service) ----
    # Points at the separate Intelligent Layer repo (FastAPI on port 8001).
    # Phase 1 is read-and-trigger only; see docs/AGENT.md.
    intelligent_layer_base_url: str = "http://localhost:8001"
    intelligent_layer_timeout_seconds: int = 10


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
