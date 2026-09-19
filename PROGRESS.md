# PROGRESS — MineralIntel

Persistent phase log. **This file is the project's memory.** Paste it at the start of every
new AI coding session so context is never lost. Never mark a phase complete without pasted
real command output as evidence.

Project root: `C:\Users\Omkar Ahirrao\Desktop\Critical Minerals`
Repo: local git repo rooted at the project folder (self-contained; the parent home-folder
repo is deliberately untouched).

---

## Environment (verified 2026-09-19)

| Item | Verified value |
|---|---|
| OS / shell | Windows, PowerShell **5.1** (build 26100) · `cmd` · Git Bash available |
| Python | **3.11.9** — `C:\Program Files\Python311\python.exe` (`py` resolves to it) |
| Node / npm | **v24.13.0** / **11.6.2** (pnpm 10.x and yarn also present) |
| Git | 2.52.0.windows.1 · identity `Omkar Ahirrao <omkarahirrao2005@gmail.com>` |
| PostgreSQL | **native 18.1**, service `postgresql-x64-18` **Running**, port **5432** accepting connections, `psql`/`initdb`/`pg_ctl` on PATH |
| Docker | CLI 29.2.1, engine **running**. Container `mineralintel-db` = PostgreSQL **15.19** on host port **5433** (volume `criticalminerals_pgdata`) — this is the verified local dev database |
| DeepSeek API key | **absent** from environment — RAG stays an optional/failing-soft layer until provided |
| Hosting accounts | unknown — must be confirmed before Phase 12 |
| PowerShell execution policy | CurrentUser = `RemoteSigned` |

---

## Phase 0 — Repo & environment setup

**Status: complete (verified)**

Objective: an empty folder → a running backend with a real HTTP check, a test suite, and a
git repo, with no invented integrations.

### Completed
- Created repo skeleton: `backend/`, `frontend/` (pending), `data/{samples,fixtures}/`,
  `scripts/`, `docs/`.
- Backend: FastAPI app, pydantic-settings config, `/api/v1/health`, `/`, CORS from env.
- `.gitignore` (excludes `.env`, `.venv`, `*.out`), `.env.example`, `docker-compose.yml`.
- `docs/DATA_SOURCES.md` — live-verified OpenAlex and Crossref facts.
- Project venv at `backend/.venv` with `pip install -e ".[dev]"`.

### Verified tests (real output)
```
$ backend\.venv\Scripts\python.exe -m pytest -q
2 passed, 2 warnings in 0.31s

$ GET /api/v1/health   -> {"status":"ok","env":"development"}
$ GET /              -> {"name":"MineralIntel API","version":"0.1.0","docs":"/docs","health":"/api/v1/health"}
$ GET /docs          -> HTTP 200
$ GET /openapi.json  -> HTTP 200
$ curl.exe -s http://127.0.0.1:8000/api/v1/health -> {"status":"ok","env":"development"}

$ python -c "import app.main" (run from C:\) -> IMPORT OK -> MineralIntel API 0.1.0
$ pip list -> mineralintel-backend 0.1.0  <project folder>   (editable install works)

$ backend\.venv\Scripts\python.exe scripts\verify_environment.py
[ok] python 3.11.9 (...\backend\.venv\Scripts\python.exe)
[ok] platform Windows 10 (AMD64)
[ok] packages {'fastapi': '0.141.1', 'pydantic': '2.13.5', 'pydantic_settings': '2.15.0',
               'sqlalchemy': '2.0.54', 'alembic': '1.20.0', 'httpx': '0.28.1'}
[ok] app_env = development
[ok] database_url = pos***el (present)
[ok] openalex_api_key = (not set)      <-- warning raised
[ok] llm_api_key = (not set)           <-- warning raised
[ok] TCP localhost:5432 accepting connections
[fail] authentication failed: FATAL: password authentication failed for user "mineralintel"
       ^ expected: the role/database do not exist yet. This is the Phase 1 blocker.
      HTTP 200 (auth: none)   X-RateLimit-Limit = 1000   X-RateLimit-Remaining = 779
[ok] OpenAlex India + 'lithium extraction' matches: 513
```

Proven that `.env` resolution is cwd-independent (repo-root `.env` loaded while cwd was
`backend/`): `app_env = marker-test`, `cors_origins = http://localhost:9999`.

### Decisions
- **Repo root = the project folder itself**, so `git init` here does not add files to the
  ambient repo rooted at `C:\Users\Omkar Ahirrao` (which tracks the entire user profile).
- **`pyproject.toml` must declare `[build-system]`** (`setuptools>=68`). Without it,
  `pip install -e .` fails on this machine:
  *"uses a build backend that is missing the 'build_editable' hook"* — global setuptools is
  58.0.0 (2021-era), below the PEP 660 threshold. Declaring the build backend resolves it.
- **Docker Postgres maps to host port 5433**, not 5432, because native PostgreSQL 18 owns
  5432 on this machine and `docker compose up` would fail to bind.
- **`.env` is resolved by absolute path**, not by bare filename. With `env_file=".env"`,
  pydantic-settings looks in the process working directory, so `uvicorn` launched from
  `backend/` would silently ignore the repo-root `.env` — a silent-configuration failure that
  is very hard to debug. Verified fixed: the repo-root `.env` is now loaded while cwd is
  `backend/`.
- **`scripts/verify_environment.py` is the standard pre-phase check.** It reports runtime,
  config (secrets masked as present/absent), PostgreSQL reachability/authentication, and live
  OpenAlex quota headers. Run it at the start of every phase and paste the output.
- **OpenAlex now requires a free API key.** The `mailto=` "polite pool" was retired in
  February 2026; `mailto` is ignored. Unauthenticated quota is only $0.01/day (≈100 filtered
  list calls), so `OPENALEX_API_KEY` must be set before real ingestion. Connector must handle
  `429` (back off/retry) distinctly from `400` (invalid filter — do **not** retry).
- **OpenAlex abstracts are only sometimes present** (0 of 20 sampled India-affiliated
  "lithium extraction" records). Abstract text must always be null-checked, and is delivered
  as an inverted index needing reconstruction.
- **DeepSeek API details verified**: base URL `https://api.deepseek.com`, OpenAI-compatible,
  model name `deepseek-flash` (legacy `deepseek-v4-flash` aliases still accepted). Key absent
  in this environment, so the AI layer must degrade gracefully.

### Known issues
- `frontend/` not yet scaffolded (deliberately deferred; backend-first).
- No database object yet — Phase 1 blocked on creating the Postgres role/database.
- Docker daemon is not running; the Docker Postgres fallback needs Docker Desktop started.

### Pending requirements (need human input, no secrets in chat)
- Create the Postgres role + database (owner must run the two `psql` commands in `README.md`)
  and set `DATABASE_URL` in `.env`.
- OpenAlex free API key → set as `OPENALEX_API_KEY` in `.env`.
- Confirm hosting accounts and whether a DeepSeek API key will be supplied.

### Next task
Phase 1 — Database foundation: SQLAlchemy models + Alembic baseline migration for `sources`,
`ingestion_jobs`, `documents`, `document_versions`, `entities`, `document_entities`,
`entity_relationships`, `relationship_evidence`, `audit_logs`; DB session management; a
`/api/v1/health/db` readiness check; and one integration test that inserts and reads back a
document against the real database.

---

## Phase 1 — Database foundation

**Status: complete (verified against a live PostgreSQL server)**

Objective: a migrated schema that enforces provenance, idempotent ingestion and entity
identity at the database level — plus a real read/write test proving it works.

### Completed
- Models (9 tables): `sources`, `ingestion_jobs`, `documents`, `document_versions`,
  `entities`, `document_entities`, `entity_relationships`, `relationship_evidence`,
  `audit_logs`; all UUID PKs (application-side `uuid4`), timezone-aware timestamps.
- Session management in `app/core/db.py` (`engine`, `SessionLocal`, `get_session`,
  `session_scope`) with `pool_pre_ping` and `connect_timeout=10`.
- `alembic.ini` + `alembic/env.py` + baseline migration
  `20260919_1336_38abbd64ce98_phase1_baseline.py`.
- `GET /api/v1/health/db` readiness endpoint that reports failure honestly (HTTP 503 with
  the real error) instead of faking success.
- Tests: `app/tests/test_models.py` (offline DDL compilation) and
  `app/tests/test_integration.py` (real database; auto-skips when none is reachable).

### Verified tests (real output)
```
$ .venv\Scripts\python.exe -m pytest -q
31 passed, 2 warnings in 0.81s

$ .venv\Scripts\python.exe -m alembic current
38abbd64ce98 (head)

$ .venv\Scripts\python.exe -m alembic check
No new upgrade operations detected.        <-- migration matches the models exactly

$ .venv\Scripts\python.exe -m alembic upgrade head
INFO  [alembic.runtime.migration] Running upgrade  -> 38abbd64ce98, phase1_baseline

$ psql "\dt"  ->  alembic_version, audit_logs, document_entities, document_versions,
                  documents, entities, entity_relationships, ingestion_jobs,
                  relationship_evidence, sources        (10 rows)

$ information_schema: documents.search_vector = tsvector, is_generated = ALWAYS
    generation_expression = to_tsvector('english'::regconfig,
      ((COALESCE(title,''::text) || ' '::text) || COALESCE(abstract,''::text)))

$ pg_indexes on documents (8): documents_pkey, ix_documents_content_hash, ix_documents_doi,
    ix_documents_normalized_title, ix_documents_patent_number,
    ix_documents_publication_date, ix_documents_search_vector (GIN),
    uq_documents_source_record

$ GET /api/v1/health    -> {"status":"ok","env":"development"}
$ GET /api/v1/health/db -> {"status":"ok","database":"mineralintel",
                            "server_version":"15.19 (Debian 15.19-1.pgdg13+2)"}
$ curl.exe /api/v1/health/db -> identical payload (verified via both clients)
```

### Decisions
- **Local dev database is the Docker container on host port 5433**, not the native service
  on 5432. The native PostgreSQL 18 install's superuser password is unknown to us, whereas
  the container is reproducible from the committed `docker-compose.yml` and persists in the
  named volume `criticalminerals_pgdata`.
- **Full-text search is a stored generated column, not a trigger.** `search_vector` is
  `GENERATED ALWAYS AS (...) STORED` over `title || abstract`, with a GIN index. PostgreSQL
  maintains it, so there is no trigger code to drift or forget.
- **Idempotency is enforced by the schema**: `UNIQUE (source_id, source_record_id)` means a
  re-run ingestion cannot duplicate a record; `UNIQUE (entity_type, normalized_name)` stops
  "Lithium" and "lithium" becoming two graph nodes.
- **`NULLS NOT DISTINCT`** (PostgreSQL 15+) is used on `document_entities` and
  `relationship_evidence` unique constraints. Without it, rows whose `evidence_location` is
  NULL are each considered distinct and a retried job could insert the same link repeatedly.
- **`connect_timeout=10` is required**, not cosmetic. While debugging this phase a host that
  silently dropped packets made Alembic hang indefinitely inside `psycopg`'s `select()`
  instead of failing fast. Diagnosed with `faulthandler.dump_traceback_later`.
- **Supabase direct DB connections cannot work from this machine.** `db.<ref>.supabase.co`
  resolves to **IPv6 only** (`2406:da1c:...`, no A record) and this machine has no IPv6 route
  (`WinError 10051 network is unreachable`). The confirmed working alternative is the
  Supavisor **pooler** over IPv4 with username `postgres.<project-ref>`; the correct region
  must be copied from the dashboard (Connect -> Session pooler), since guessing the region
  returns `FATAL: (ENOTFOUND) tenant/user ... not found`.
- **Supabase Storage is available and authenticated** (verified: `GET /storage/v1/bucket`
  with the secret key -> HTTP 200, zero buckets; `GET /storage/v1/version` -> 1.73.1).
  Supabase is therefore the project's object-storage layer for later document capture, while
  PostgreSQL stays local for development. The secret key is server-side only and must never
  reach the frontend.

### Known issues
- `frontend/` still not scaffolded (deliberately deferred; backend-first).
- `OPENALEX_API_KEY` still unset, so Phase 2 real ingestion is capped at the anonymous
  $0.01/day budget.
- The Supabase database is not yet wired: blocked on the pooler region/connection string.
- Docker Desktop must be running for the dev database (it is currently up).

### Next task
Phase 2 — First verified connector (OpenAlex): `SourceConnector` interface, paginated fetch,
`429` back-off distinct from `400` (do not retry), inverted-index abstract reconstruction,
idempotent upsert keyed on the OpenAlex work ID, job rows with counts and `error_log`, a CLI
entrypoint, and tests against a mocked HTTP layer.

**Note:** the phase plan must be rebuilt around verified facts — OpenAlex replaced the
`mailto` polite pool with API keys in February 2026, so most tutorials are now wrong.
`docs/DATA_SOURCES.md` holds the confirmed details.