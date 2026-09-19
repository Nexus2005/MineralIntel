"""Environment and connectivity verifier for MineralIntel.

Run this before starting any phase. It prints real, observable facts and never
prints secrets (passwords and API keys are masked or reported as present/absent).

Usage (from the repo root, using the backend venv):
    backend\.venv\Scripts\python.exe scripts\verify_environment.py
"""

from __future__ import annotations

import importlib
import platform
import socket
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

PASS, WARN, FAIL = "[ok]", "[warn]", "[fail]"


def mask(value: str) -> str:
    """Never echo a secret. Report presence only."""
    if not value:
        return "(not set)"
    if len(value) <= 6:
        return "present (masked)"
    return f"{value[:3]}***{value[-2:]} (present)"


def check_runtime() -> None:
    print("== Runtime ==")
    print(f"{PASS} python {sys.version.split()[0]} ({sys.executable})")
    print(f"{PASS} platform {platform.system()} {platform.release()} ({platform.machine()})")
    try:
        packages = ["fastapi", "pydantic", "pydantic_settings", "sqlalchemy", "alembic", "httpx"]
        versions = {}
        for name in packages:
            module = importlib.import_module(name)
            versions[name] = getattr(module, "__version__", "unknown")
        print(f"{PASS} packages {versions}")
    except ModuleNotFoundError as exc:
        print(f"{FAIL} missing package: {exc.name} - run: pip install -e \".[dev]\" from backend/")


def check_settings() -> tuple[str, str, str]:
    print("\n== Configuration (.env) ==")
    try:
        from app.core.config import settings
    except Exception as exc:  # noqa: BLE001 - report any config problem verbatim
        print(f"{FAIL} could not load settings: {exc}") 
        return "", "", ""

    print(f"{PASS} app_env = {settings.app_env}")
    print(f"{PASS} database_url = {mask(settings.database_url)}")
    print(f"{PASS} cors_origins = {settings.cors_origins}")
    print(f"{PASS} openalex_api_key = {mask(settings.openalex_api_key)}")
    print(f"{PASS} llm_api_key = {mask(settings.llm_api_key)}")
    if not settings.openalex_api_key:
        print(f"{WARN} no OPENALEX_API_KEY: unauthenticated quota is only $0.01/day")
    if not settings.llm_api_key:
        print(f"{WARN} no LLM key: the AI layer must degrade gracefully (by design)")
    return settings.database_url, settings.openalex_api_key, settings.contact_email


def check_database(database_url: str) -> None:
    print("\n== PostgreSQL reachability ==")
    if not database_url:
        print(f"{WARN} skipped (no database_url)")
        return
    try:
        # postgresql+psycopg://user:pass@host:port/dbname
        after_scheme = database_url.split("://", 1)[1]
        authority = after_scheme.split("@", 1)[-1]
        host_port = authority.split("/", 1)[0]
        host, _, port = host_port.partition(":")
        port_num = int(port or 5432)
    except Exception as exc:  # noqa: BLE001
        print(f"{FAIL} could not parse database_url: {exc}")
        return

    try:
        with socket.create_connection((host, port_num), timeout=5):
            print(f"{PASS} TCP {host}:{port_num} accepting connections")
    except OSError as exc:
        print(f"{FAIL} TCP {host}:{port_num} unreachable: {exc}")
        return

    try:
        import psycopg

        dsn = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute("select current_database(), current_user, version()")
                db_name, db_user, version = cur.fetchone()
        print(f"{PASS} authenticated as {db_user} on database {db_name}")
        print(f"      {version.split(',')[0]}")
    except Exception as exc:  # noqa: BLE001
        print(f"{FAIL} authentication failed: {type(exc).__name__}: {exc}")
        print("      set the real password in DATABASE_URL inside .env (never commit it)")


def check_openalex(api_key: str, contact_email: str) -> None:
    print("\n== OpenAlex API (first evidence source) ==")
    try:
        import httpx
    except ModuleNotFoundError:
        print(f"{FAIL} httpx not installed")
        return

    params = {
        "filter": "title_and_abstract.search:lithium extraction,"
        "institutions.country_code:IN",
        "per-page": "1",
        "select": "id,doi,title,publication_year",
    }
    if api_key:
        params["api_key"] = api_key
    headers = {"User-Agent": f"MineralIntel/0.1 (mailto:{contact_email})"} if contact_email else {}

    try:
        response = httpx.get(
            "https://api.openalex.org/works", params=params, headers=headers, timeout=30
        )
        print(f"      HTTP {response.status_code} (auth: {'key' if api_key else 'none'})")
        for header in ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"):
            if header in response.headers:
                print(f"      {header} = {response.headers[header]}")
        if response.status_code == 200:
            body = response.json()
            print(f"{PASS} India + 'lithium extraction' matches: {body['meta']['count']}")
        elif response.status_code == 429:
            print(f"{WARN} 429 quota exceeded - back off, or add a free API key")
        else:
            print(f"{FAIL} unexpected status {response.status_code}")
    except Exception as exc:  # noqa: BLE001
        print(f"{FAIL} request failed: {type(exc).__name__}: {exc}")


def main() -> int:
    print("MineralIntel environment verification")
    print(f"repo root: {REPO_ROOT}\n")
    check_runtime()
    database_url, api_key, contact_email = check_settings()
    check_database(database_url)
    check_openalex(api_key, contact_email)
    print("\nDone. Record the output in PROGRESS.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
