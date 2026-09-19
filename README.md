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

### 1. Database

A native **PostgreSQL 18** server is already installed and running on port **5432**
(service `postgresql-x64-18`). Create the project role and database once:

```powershell
# You will be prompted for the postgres superuser password you set at install time.
psql -U postgres -c "CREATE ROLE mineralintel LOGIN PASSWORD 'choose-a-password';"
psql -U postgres -c "CREATE DATABASE mineralintel OWNER mineralintel;"
```

Then copy the example env file and put that same password into `DATABASE_URL`:

```powershell
Copy-Item .env.example .env
notepad .env    # edit DATABASE_URL only; never commit .env
```

If you prefer Docker instead, `docker compose up -d db` starts PostgreSQL 15 on host port
**5433** (chosen so it cannot collide with the native server on 5432); use the commented
`DATABASE_URL` in `.env.example`.

### 2. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Verify:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# -> {"status":"ok","env":"development"}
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
