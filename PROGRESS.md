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
| Docker | CLI 29.2.1 present, **daemon NOT running** (Docker Desktop engine not started) |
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
```

### Decisions
- **Repo root = the project folder itself**, so `git init` here does not add files to the
  ambient repo rooted at `C:\Users\Omkar Ahirrao` (which tracks the entire user profile).
- **`pyproject.toml` must declare `[build-system]`** (`setuptools>=68`). Without it,
  `pip install -e .` fails on this machine:
  *"uses a build backend that is missing the 'build_editable' hook"* — global setuptools is
  58.0.0 (2021-era), below the PEP 660 threshold. Declaring the build backend resolves it.
- **Docker Postgres maps to host port 5433**, not 5432, because native PostgreSQL 18 owns
  5432 on this machine and `docker compose up` would fail to bind.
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
**Status: not started** (blocked on `DATABASE_URL` credentials).

## Phase 2 — First verified connector (OpenAlex)
**Status: not started** (blocked on `OPENALEX_API_KEY`).
Note: rebuild the phase plan around verified facts — OpenAlex changed its auth model after
most tutorials were written; `docs/DATA_SOURCES.md` holds the confirmed details.