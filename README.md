# MineralIntel

**Evidence-backed intelligence for India's critical-minerals ecosystem.**
CMiH 2026 · Problem Statement 02 — Smart Technology & Patent Tracker for Critical Minerals.

Cross-source search, provenance for every record, and an evidence graph where every
relationship carries type, evidence, extraction method, confidence and review status.

> MineralIntel is **not** a mineral-deposit prediction system. It does not claim validated
> predictions, and it does not treat patent locations or publication counts as evidence
> of deposits.

## Status

Phases 0-1 complete (see `PROGRESS.md`). Backend-first: the API, ingestion, provenance and
search are built and verified before any UI polish.

## Repository layout

```
backend/     FastAPI + SQLAlchemy + Alembic (Python 3.11)
frontend/    Next.js + TypeScript + Tailwind (Phase 7)
data/        samples/ (dev-only, clearly labelled) and fixtures/ (tests)
scripts/     operational scripts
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
