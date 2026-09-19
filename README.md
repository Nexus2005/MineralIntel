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
docs/        DATA_SOURCES, API, TESTING, DEPLOYMENT
PROGRESS.md  persistent phase log - the project's memory
```

## Local setup (Windows PowerShell)

### 1. Database (verified working path)

```powershell
docker compose up -d db
docker compose ps
# mineralintel-db   ...   Up (healthy)   0.0.0.0:5433->5432/tcp
```

Host port **5433** is deliberate: a native PostgreSQL 18 service already owns 5432 on this
machine, so mapping to 5432 would fail to bind. Data persists in the named volume
`criticalminerals_pgdata`, and the container can be recreated at any time without data loss.

Create the env file (it is gitignored - never commit it):

```powershell
Copy-Item .env.example .env
notepad .env
# DATABASE_URL=postgresql+psycopg://mineralintel:mineralintel@127.0.0.1:5433/mineralintel
```

Alternative: to use the already-installed native **PostgreSQL 18** on port 5432 instead,
create the role and database once and put that password in `DATABASE_URL`:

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
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Apply the schema, then verify both endpoints:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m alembic check
# -> No new upgrade operations detected.

Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# -> {"status":"ok","env":"development"}
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
# -> {"status":"ok","database":"mineralintel","server_version":"15.19"}
```

Tests:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q
```

## Conventions

- Backend-first. Functional and legible UI, no visual polish until the pipeline works.
- No mock data in production code paths; dev samples live in `data/samples/` and are labelled.
- No invented endpoints, keys or dataset URLs — every integration is verified against the
  live source and recorded in `docs/DATA_SOURCES.md`.
