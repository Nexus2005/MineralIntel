# MineralIntel

**Evidence-backed intelligence for India's critical-minerals ecosystem.**
CMiH 2026 · Problem Statement 02 — Smart Technology & Patent Tracker for Critical Minerals.

Cross-source search, provenance for every record, and an evidence graph where every
relationship carries type, evidence, extraction method, confidence and review status.

> MineralIntel is **not** a mineral-deposit prediction system. It does not claim validated
> predictions, and it does not treat patent locations or publication counts as evidence
> of deposits.

## Status

Phases 0–3 complete and verified against real data (see `PROGRESS.md`).

| Layer | State |
|---|---|
| Database | 9 tables + Alembic baseline on Supabase PostgreSQL 17.6, `alembic check` clean |
| Ingestion | OpenAlex connector; **25 lithium + 9 cobalt records** ingested with provenance |
| Idempotency | Re-running an identical ingestion creates 0 duplicates (`unchanged=10/10`) |
| Read APIs | search, documents, sources, metrics, ingestion jobs/run — all DB-backed |
| AI assistant | Live grounded answers via tokenharbor (`deepseek-v4.1-flash`), citations validated |
| Frontend | 5 pages, production build clean, every panel fed by a live endpoint |
| Tests | **97 passed** (backend, against Supabase) · frontend type-checked |

## UI pages

| Route | What it shows |
|---|---|
| `/` | Live health (API + DB version), DB-backed metric cards, records-by-year and by-type from real counts |
| `/search` | Full-text search with type/year/source filters, sort, pagination, deep links (`?q=`) |
| `/documents/[id]` | Full provenance — source, DOI, dates, original URL, raw upstream metadata |
| `/assistant` | Grounded Q&A: cited answer + retrieved evidence, honest "insufficient evidence" state |
| `/sources` | Connector list with live document counts, job history, and a working ingest trigger |

The visual language follows the supplied `login.html` / `builder.html` references: Inter
typography, `#167dff` primary blue, white cards on a soft dot-grid canvas. It is a
functional evidence UI, not a decorated mockup — every number is a live database value.

## API surface

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Process liveness |
| GET | `/api/v1/health/db` | Database reachability + real server version (503 body is informative, not generic) |
| GET | `/api/v1/search` | FTS over title+abstract (`websearch_to_tsquery` + `ts_rank`), filters, pagination |
| GET | `/api/v1/documents/{id}` | One record with full provenance and preserved raw metadata |
| GET | `/api/v1/sources` | Sources with document counts and last job status |
| GET | `/api/v1/metrics` | DB-backed counts (by type, by year, missing dates disclosed) |
| GET | `/api/v1/ingestion/jobs` | Recent jobs with real counters and error log |
| POST | `/api/v1/ingestion/run` | Trigger a real ingestion; 409 if an identical run is active |
| POST | `/api/v1/assistant/ask` | Grounded answer with validated citations, or an honest fallback |

## Repository layout

```
backend/     FastAPI + SQLAlchemy + Alembic (Python 3.11)
frontend/    Next.js 16 + TypeScript + Tailwind v4
data/        samples/ (dev-only, clearly labelled) and fixtures/ (tests)
scripts/     operational scripts (environment verifier, pooler-region finder, LLM probe)
docs/        DATA_SOURCES, API, TESTING, DEPLOYMENT, AGENT (Intelligent Layer connection)
PROGRESS.md  persistent phase log - the project's memory
```

## Run it — one command from the project root

Everything is driven by `run.ps1` (with `run.cmd` as a wrapper for `cmd.exe` or
double-clicking). All paths are derived from the script location, so it works from any
working directory.

```powershell
.\run.ps1              # start backend + frontend, wait until both answer, stream status
.\run.ps1 setup        # first time only: venv, dependencies, .env, frontend/.env.local
.\run.ps1 status       # is it up? DB version, indexed record counts
.\run.ps1 migrate      # apply migrations and verify schema matches the models
.\run.ps1 test         # backend pytest suite + frontend build (type-checks)
.\run.ps1 stop         # stop servers, and clear anything stale holding the ports
.\run.ps1 logs         # tail backend and frontend logs
.\run.ps1 ingest -- --query "cobalt recycling" --country IN --limit 25
.\run.ps1 help         # full usage
```

Then open **http://localhost:3000** (UI) or **http://127.0.0.1:8000/docs** (interactive API docs).

Why this exists, rather than two terminals:

| Behaviour | Why it matters |
|---|---|
| Detects a port already in use and **refuses** to start a second server | A stale server makes the API look "running" while serving old code — this actually happened during development (a new route returned 404 against a live process) |
| `stop` kills the process **tree** (`taskkill /T`) and anything still holding the ports | `next dev` and `uvicorn --reload` both spawn children; leaving orphans behind is the root cause of the above |
| Waits until the backend actually answers before declaring success | Prevents "it started" claims that are not true yet |
| Reports the 503 database body as content, not as a crash | A paused Supabase project is a database problem, not an app failure |
| `-Detach` starts in the background; re-running `start` is idempotent | Safe to run in scripts and CI |

Useful flags: `-Detach`, `-BackendPort`, `-FrontendPort`.

## Manual setup (if you prefer to do it by hand)

### 1. Environment file

```powershell
Copy-Item .env.example .env
notepad .env
```

Never commit `.env` and never paste its contents into a chat — it holds the database
password and API keys.

### 2. Database

The default is **Supabase over the IPv4 pooler** (see §1b). For a fully offline setup, a
local Docker PostgreSQL 15 is available on host port **5433**:

```powershell
docker compose up -d db
docker compose ps
# mineralintel-db   ...   Up (healthy)   0.0.0.0:5433->5432/tcp
```

Host port **5433** is deliberate: a native PostgreSQL 18 service already owns 5432 on this
machine, so mapping to 5432 would fail to bind. Data persists in the named volume
`criticalminerals_pgdata`.

```powershell
# DATABASE_URL=postgresql+psycopg://mineralintel:mineralintel@127.0.0.1:5433/mineralintel
```

Alternative: use the native **PostgreSQL 18** on 5432 — create the role and database once:

```powershell
# You will be prompted for the postgres superuser password you set at install time.
psql -U postgres -c "CREATE ROLE mineralintel LOGIN PASSWORD 'choose-a-password';"
psql -U postgres -c "CREATE DATABASE mineralintel OWNER mineralintel;"
```

### 1b. Supabase (database, and storage for later phases)

The **direct** connection string Supabase shows in the dashboard
(`...@db.<project-ref>.supabase.co:5432/postgres`) is **IPv6-only** and cannot be reached
from a network without an IPv6 route. Use the **pooler** over IPv4 instead:

```
postgresql+psycopg://postgres.<project-ref>:<password>@aws-0-ap-southeast-2.pooler.supabase.com:5432/postgres
```

- Username is `postgres.<project-ref>`, **not** `postgres`.
- Port **5432** is session mode (safe for migrations and SQLAlchemy); 6543 is transaction mode.
- **Percent-encode the password**: a literal `@` must be written `%40`, otherwise the URL
  parses to the wrong host.
- The region for this project is **ap-southeast-2**. If it ever changes, run:

```powershell
$env:SUPA_PW = '<database password>'
backend\.venv\Scripts\python.exe scripts\find_pooler_region.py
Remove-Item Env:SUPA_PW
```

The local Docker database on port 5433 stays available as an offline fallback (one line swap
in `.env`); Supabase free-tier projects pause after inactivity, which shows up as
`/api/v1/health/db` returning 503.

### 2. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m alembic upgrade head     # apply the schema
.venv\Scripts\python.exe -m alembic check            # -> No new upgrade operations detected.
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Note: `uvicorn` must be started **from `backend/`** so that `app.main:app` resolves.
The repo-root `.env` is located by absolute path in `config.py`, so the app does not need
to be launched from the root. (`.\run.ps1` handles all of this for you.)

Apply the schema, then verify both endpoints:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# -> {"status":"ok","env":"development"}
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
# -> {"status":"ok","database":"postgres","server_version":"17.6"}
```

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev        # http://localhost:3000
```

`frontend/.env.local` holds `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`.

### 4. Tests

```powershell
.\run.ps1 test     # backend suite + frontend build
```

Or individually:

```powershell
cd backend;  .venv\Scripts\python.exe -m pytest -q
cd frontend; npm run build
```

## Conventions

- Backend-first. Functional and legible UI, no visual polish until the pipeline works.
- No mock data in production code paths; dev samples live in `data/samples/` and are labelled.
- No invented endpoints, keys or dataset URLs — every integration is verified against the
  live source and recorded in `docs/DATA_SOURCES.md`.
