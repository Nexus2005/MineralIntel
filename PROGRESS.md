# PROGRESS — MineralIntel

Persistent phase log. **This file is the project's memory.** Paste it at the start of every
new AI coding session so context is never lost. Never mark a phase complete without pasted
real command output as evidence.

Project root: `<project-root>`
Repo: local git repo rooted at the project folder (self-contained; the parent home-folder
repo is deliberately untouched).

---

## Environment (verified 2026-09-19)

| Item | Verified value |
|---|---|
| OS / shell | Windows, PowerShell **5.1** (build 26100) · `cmd` · Git Bash available |
| Python | **3.11.9** — `C:\Program Files\Python311\python.exe` (`py` resolves to it) |
| Node / npm | **v24.13.0** / **11.6.2** (pnpm 10.x and yarn also present) |
| Git | 2.52.0.windows.1 |
| PostgreSQL | **native 18.1**, service `postgresql-x64-18` **Running**, port **5432** accepting connections, `psql`/`initdb`/`pg_ctl` on PATH |
| Supabase DB | project `<project-ref>`, **PostgreSQL 17.6**, reached over IPv4 via the Supavisor pooler at **`aws-0-<region>.pooler.supabase.com:5432`**. User `postgres.<project-ref>`. Migrations applied and verified |
| Supabase Storage | reachable over HTTPS, authenticated (`/storage/v1/version` -> 1.73.1). Reserved for captured documents |
| OpenAlex | free API key **present and verified**: `X-RateLimit-Limit = 10000`, `X-RateLimit-Limit-USD = 1`, 10 credits ($0.0001) per list call -> **~1000 filtered list calls/day** (vs ~100 unauthenticated) |
| Docker | CLI 29.2.1, engine **running**. Container `mineralintel-db` = PostgreSQL **15.19** on host port **5433** (volume `criticalminerals_pgdata`) — this is the verified local dev database |
| DeepSeek API key | **absent** from environment — RAG stays an optional/failing-soft layer until provided |
| Hosting accounts | unknown — must be confirmed before Phase 12 |
| PowerShell execution policy | CurrentUser = `RemoteSigned` |

---

## Phase 2 — First real connector (OpenAlex)

**Status: complete (verified)**

Objective: real records flowing from a real source into the real database, with retry
policy, idempotency, provenance and a job log — plus honest handling of missing abstracts.

### Completed
- `app/services/ingestion/base.py` — `SourceConnector` interface, `FetchPage`,
  `MappedRecord`, and a typed error hierarchy: `PermanentSourceError` (400 — never
  retried), `TransientSourceError` (5xx — exponential back-off), `RateLimitedError`
  (429 — honours the server's `Retry-After` before our own back-off).
- `app/services/ingestion/openalex.py` — verified connector: cursor paging
  (`per_page` max 100), key-authenticated quota, inverted-index abstract
  reconstruction, DOI prefix stripping, OpenAlex→our `document_type` mapping,
  author/institution-country extraction. Behaviour claims are documented in
  `docs/DATA_SOURCES.md`, all confirmed live before coding.
- `app/services/ingestion/runner.py` — source row upsert, job row lifecycle
  (`running` → `succeeded|partial|failed`, never left dangling), per-record SAVEPOINT
  so one bad record cannot poison the batch, content-hash change detection with
  `document_versions` snapshots, idempotent upsert on
  `(source_id, source_record_id)`.
- `app/repositories/documents.py` — upsert + versioning logic.
- `app/workers/ingest.py` — CLI with a `--dry-run` mode as the documented first step
  (verifies quota/filters/mapping with zero DB writes).

### Bug found and fixed during testing
- Runner bug (real, caught by tests): when a transient error exhausted its retries,
  the exception escaped `run()` and the job row stayed `running` forever with no
  counts and no `error_log` — exactly the failure the job table exists to prevent.
  Fixed: exhausted retries now break the loop with `fatal` set, so `_finish` closes
  the job with status `failed` and a full error log.
- Test-helper bug: `record("boom")` was uniquified to `boom-<hex>`, so the fake
  connector's error trigger never fired.

### Verified tests (real output)
- `python -m pytest app/tests -q` → **`75 passed, 2 warnings in 129.57s`** (against
  Supabase; ~15s against local Docker Postgres).
- `test_ingestion_runner.py` alone → `10 passed in 111.19s`.

### Live end-to-end dry-run (real API, real key, no DB writes)
```
source : openalex
filter : title_and_abstract.search:lithium extraction,institutions.country_code:IN
matched upstream: 513
fetched         : 5 records (dry run, nothing written)
  W7213538676  paper  2026-09-18  doi:10.11591/ijece.v16i5.pp2365-2378  abstract: 2213 chars
  W7210270731  paper  2026-09-06  doi:10.1016/j.talanta.2026.130571  abstract: none
  notes        : "no abstract available upstream; no open-access copy"
```
Reconstructed abstracts (2213/1579 chars) prove the inverted-index rebuild works on
live data; the null-abstract record proves the missing-data path is honest.

### Not yet done (next)
- Entity extraction & linking (Phase 5), evidence graph (Phase 8).
- Frontend is dev-verified locally; not yet deployed to a public URL (Phase 12).

### Phase 4 — unified runner (`run.ps1` / `run.cmd`) (verified same session)
Gap reported by the user: there was **no single command** — the README required two
terminals and manual `cd` into each directory. Now:

```
.\run.ps1            # dev (start + wait + stream), default
.\run.ps1 setup      # venv, deps, .env, frontend/.env.local
.\run.ps1 migrate    # alembic upgrade + schema-vs-model check
.\run.ps1 test       # backend pytest + frontend build
.\run.ps1 status     # ports, health, DB version, indexed counts
.\run.ps1 start      # background (idempotent)
.\run.ps1 stop       # kills pid tree + anything stale on the ports
.\run.ps1 logs       # tail backend/frontend logs
.\run.ps1 ingest -- --query "..." --country IN --limit 25
.\run.ps1 help
```
`run.cmd` is a `cmd.exe` wrapper using `-ExecutionPolicy Bypass` so it cannot be blocked
by execution policy. Runner state (pids, logs) lives in `.run/`, which is gitignored.

Design decisions were driven by failures hit earlier in this project, not by preference:
- **Port collision detection**: two uvicorn processes silently held port 8000 and the live
  one served *old code* — a new route 404'd against a "running" server. The runner now
  refuses to start a second server and says which pid holds the port.
- **`taskkill /T`**: `uvicorn --reload` and `next dev` both spawn children; killing only the
  launcher leaves the listener behind, which is how the orphan above survived.
- **Wait-for-answer before claiming success**, so "started" is never asserted prematurely.
- **503 treated as a valid answer**, not a crash: a paused Supabase project is a DB
  problem and `status` reports `error_type`/`detail` verbatim.

Bugs found while building and testing the runner (both fixed):
1. **`migrate` aborted with `NativeCommandError`.** With `$ErrorActionPreference = 'Stop'`,
   PowerShell treats *any* stderr from a native command as terminating — and alembic logs
   `INFO [alembic.runtime.migration] ...` to **stderr**, so a successful migration looked
   like a fatal error. Fixed with `Invoke-Native`/`Get-NativeOutput` helpers that scope
   `ErrorActionPreference` to `Continue` and merge stderr into the output stream, while
   still checking `$LASTEXITCODE` explicitly.
2. **Comment-based help was invisible** to `Get-Help` because a `#!/usr/bin/env pwsh`
   shebang line preceded the help block. Removed the shebang (meaningless on Windows).

Verified this session: `stop` freed stale pids on 8000/3000; `status` reported honest
failures while everything was down; one `dev` command started both services, waited, and
reported `postgres 17.6 / 34 records / 1 source / 4 jobs / frontend HTTP 200`;
re-running `start` did **not** duplicate servers; `migrate` reported
`migrations applied` + `schema matches the models exactly`; `ingest -- ... --dry-run`
forwarded arguments correctly; `run.cmd status` exited 0.

**Data-quality observation (for Phase 5):** an unfiltered
`title_and_abstract.search:lithium extraction` dry run returned 16,518 matches including
near-duplicate low-quality Zenodo deposits (two records with the identical title
"HCTGS v39" and sequential DOIs). OpenAlex keyword matching is loose, so relevance
filtering and entity-level verification are genuinely necessary — keyword match alone is
not evidence. The 34 records already ingested (country=IN filtered) are legitimate
research papers, but this is a warning against presenting raw keyword counts as findings.

### Phase 3 — AI assistant + functional UI (verified same session)
- **LLM provider resolved (a real dead end, documented).** The supplied tokenharbor
  key does NOT work against `tokenharbor.com`: that domain is **parked for sale**
  (302 -> domain broker). DNS resolves and port 80 answers, but TCP 443 times out.
  The live host is **`tokenharbor.ai`** (`.env` `LLM_BASE_URL=https://tokenharbor.ai/v1`).
  Working model string on the wire: **`deepseek-v4.1-flash`**. `.env.example` now warns
  not to "fix" this back to `.com`.
- **RAG pipeline built** (`app/services/rag/{llm,assistant}.py`, `POST /api/v1/assistant/ask`):
  retrieve top-K via FTS -> bounded evidence context -> generate -> **validate cited IDs
  against the retrieved set** -> return. Statuses: `answered`, `insufficient_evidence`,
  `ai_unavailable`, `error`.
- **Bug found and fixed:** the evidence block demonstrated records as `[<uuid>] Title`
  while the system prompt required citations as `[doc:<uuid>]` — a format mismatch that
  made the model emit no usable citation tokens. Demonstration now matches the required
  format, and provider errors surface the real reason instead of only the class name.
- **Live proof (HTTP, not internal call):** `status=answered`, `model=deepseek-v4.1-flash`,
  `latency=1483ms`, 5 citations, 5 evidence rows. The answer separated
  **"What the records state"** from **"Interpretation (not stated in the records)"** and
  explicitly reported that the records do **not** describe brine evaporation or hard-rock
  acid leaching — the honest-refusal behaviour the PRD requires.
- **UI built** (5 pages, Next.js 16 / React 19 / Tailwind v4), design language taken from
  the supplied `login.html` / `builder.html` references: `/`, `/search`,
  `/documents/[id]`, `/assistant`, `/sources`. Every panel is fed by a live endpoint;
  loading / empty / error / 503 states are all handled.
- **Ingestion API added** (`app/api/v1/ingestion.py`): `GET /ingestion/jobs` and
  `POST /ingestion/run` (background thread, own session). A duplicate identical run is
  rejected with **409** via the partial unique index from Phase 2b.
- **Reconciling counters fixed:** `fetched` did not equal created+updated+failed because
  `records_unchanged` was tracked in memory but never persisted. Added the column
  (migration `1df95234f646`, incl. the CHECK constraint that Alembic does not autodetect),
  surfaced it in the API and the jobs table. Verified: `fetched=10 = 0+0+10+0`.
- **Verified live through HTTP:** POST-triggered ingestion `fetched=10 created=9 failed=0`;
  identical re-run `unchanged=10`; metrics `34 documents / 1 source / 4 jobs`; search
  `q=lithium` -> 23 hits; all 10 routes present in `/openapi.json`.
- **Two bugs caught by verification, not assumed away:**
  1. `GET /ingestion/jobs?limit=500` was silently clamped instead of rejected — the test
     expected 422. Fixed with `Query(ge=1, le=100)` so the contract is explicit.
  2. A stale `uvicorn` from earlier in the session held port 8000, so the new process
     failed to bind (`Errno 10048`) and served **old code missing the new routes**. Only
     noticed because `/api/v1/ingestion/jobs` returned 404 against a "running" server.
- Tests: **`97 passed, 2 warnings in 182.91s`** (full suite, against Supabase);
  frontend `npm run build` compiles and type-checks all 5 routes.
- **Known limitation (documented, not hidden):** the run executes in an in-process thread
  (MVP DB-backed job model, no Redis). If the API process restarts mid-run the job row
  remains `running`; the CLI (`python -m app.workers.ingest`) is the durable path for
  large backfills. Jobs created before migration `1df95234f646` show `unchanged=0` and so
  cannot reconcile retroactively — their counters were recorded before the column existed.

### Phase 2b — read APIs + idempotency fix (verified same session)
- **Real ingestion into Supabase:** first run `created=25`, identical re-run
  `created=0 unchanged=25` — idempotency proven on the live DB.
- **Bug found by the database:** `ingestion_jobs.idempotency_key` was a plain UNIQUE
  constraint, so a legitimate re-run crashed with `UniqueViolation`. The constraint
  blocked re-runs after completion instead of only blocking concurrent duplicates.
  Fixed with migration `f50651d0d474`: plain constraint dropped, replaced by a
  **partial unique index** on `status IN ('queued','running')` so at most one active
  job per key exists while completed jobs never block re-runs. `alembic check` clean.
- **Read APIs added** (`app/api/v1/records.py` + `app/repositories/search.py`):
  `/api/v1/search` (websearch_to_tsquery FTS + rank, filters: type/source/year,
  constrained sort keys, pagination), `/api/v1/documents/{id}` (full provenance),
  `/api/v1/sources` (per-source doc counts + last job), `/api/v1/metrics`
  (DB-backed counts incl. by-type/by-year; missing dates disclosed separately).
- **Verified live** against the 25 real OpenAlex records: `q=lithium` → 22 results
  with `ts_rank` ordering and `sort=date_desc`; document detail returned DOI,
  1667-char reconstructed abstract, source_url, full raw upstream metadata.
- Tests: `83 passed, 2 warnings in 170.58s` (full suite, against Supabase);
  `test_records_api.py` → `8 passed in 43.20s`.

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
  ambient repo rooted at `<home-dir>` (which tracks the entire user profile).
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
  resolves to **IPv6 only** (`<ipv6-prefix>`, no A record) and this machine has no IPv6 route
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
- The Supabase **publishable** key returns HTTP 401 on `/rest/v1/`, while the **secret** key
  authenticates (HTTP 200 on `/storage/v1/bucket`). The publishable key is probably mistyped
  or already rotated — worth re-copying before any client-side Supabase use.
- Supabase free-tier projects pause after a period of inactivity; a paused project will make
  `/api/v1/health/db` return 503 until the dashboard resumes it. The local Docker database
  (port 5433) remains the offline fallback.
- The Supabase secret key and database password were pasted into a chat transcript during
  setup and **should be rotated** (Settings -> API and Settings -> Database).
- Docker Desktop must be running for the local fallback database (it is currently up).

### Next task
Phase 2 — First verified connector (OpenAlex): `SourceConnector` interface, paginated fetch,
`429` back-off distinct from `400` (do not retry), inverted-index abstract reconstruction,
idempotent upsert keyed on the OpenAlex work ID, job rows with counts and `error_log`, a CLI
entrypoint, and tests against a mocked HTTP layer.

**Note:** the phase plan must be rebuilt around verified facts — OpenAlex replaced the
`mailto` polite pool with API keys in February 2026, so most tutorials are now wrong.
`docs/DATA_SOURCES.md` holds the confirmed details.

---

## Phase 1b — Supabase (database + storage) and frontend shell

**Status: complete (verified against live Supabase and a production frontend build)**

Objective: connect the application to the user's Supabase project and stand up the Next.js
frontend per the locked stack.

### Supabase database: solved, and the IPv6 trap

The connection string Supabase's dashboard hands out is the **direct** one:

```
postgresql://postgres:[YOUR-PASSWORD]@db.<project-ref>.supabase.co:5432/postgres
```

**That string cannot work on this machine.** `db.<ref>.supabase.co` resolves to **IPv6 only**
(`<ipv6-address>`, no A record) and there is no IPv6 route here
(`WinError 10051 network is unreachable`). The dashboard also does not surface the pooler
region in that panel, so guessing it is a trap: probing the wrong regions returns
`FATAL: (ENOTFOUND) tenant/user postgres.<project-ref> not found`, which looks like a
credential failure but is actually a *wrong-host* failure.

Rather than ask for the right string, the region was **discovered by probing** 80
host/prefix/port combinations in parallel (`scripts/find_pooler_region.py`, run once,
`aws-0`/`aws-1` x 20 regions x ports 5432/6543). Exactly one region had the tenant:

```
aws-0-ap-southeast-2.pooler.supabase.com:5432 -> SUCCESS  db=postgres  PostgreSQL 17.6
aws-0-ap-southeast-2.pooler.supabase.com:6543 -> SUCCESS  db=postgres  PostgreSQL 17.6
```

**Session mode (5432) is used** rather than transaction mode (6543), because session mode is
the safe choice for migrations and for SQLAlchemy's connection handling.

### Completed
- `DATABASE_URL` now points at the Supabase pooler. **The `@` in the password must be
  percent-encoded as `%40`** or the URL parses to the wrong host.
- Migration applied to Supabase and verified; local Docker Database retained as documented
  fallback (one commented line in `.env`).
- Frontend scaffolded with `create-next-app` (Next **16.3.5**, React 19.2.8, Tailwind **v4**,
  TypeScript, App Router, `src/`). Flags used: `--typescript --tailwind --eslint --app
  --src-dir --use-npm --empty --disable-git --yes`. Note `--no-turbopack` does **not** exist
  in this CLI version, and `--disable-git` avoids a nested repository.
- `frontend/src/lib/{api-client.ts,types.ts}` plus a dashboard page that renders **real
  backend state**, including the 503 body when the database is down.
- `frontend/.env.local` holds `NEXT_PUBLIC_API_BASE_URL`; confirmed ignored
  (`frontend/.gitignore:34:.env*`).

### Verified tests (real output)
```
$ .venv\Scripts\python.exe -m alembic current          (against Supabase)
38abbd64ce98 (head)

$ .venv\Scripts\python.exe -m alembic check            (against Supabase)
No new upgrade operations detected.

$ .venv\Scripts\python.exe -m pytest -q                (integration tests vs Supabase)
31 passed, 2 warnings in 24.82s      <- 24.8s vs 0.9s locally: genuinely networked

$ psql <pooler> -c "\dt"     -> 10 tables: alembic_version, audit_logs, document_entities,
    document_versions, documents, entities, entity_relationships, ingestion_jobs,
    relationship_evidence, sources
$ select version_num from alembic_version;  -> 38abbd64ce98

$ GET /api/v1/health/db      -> {"status":"ok","database":"postgres","server_version":"17.6"}

$ npm run build   (frontend)
Compiled successfully in 2.7s
Finished TypeScript in 1690ms
Route (app):  /  and  /_not-found      <- 3/3 static pages generated
```

### Decisions
- **Supabase Postgres is the primary database**; the local Docker container on 5433 is the
  documented offline fallback. Both were verified working.
- **A silently-killed long command does not mean the work failed.** A 30s tool timeout killed
  a `pg_ctl` and an `alembic upgrade` shell while the underlying work had already completed.
  The correct response is to verify external state (`alembic current`, `\dt`), not to assume
  failure and re-run blindly. Re-running `upgrade head` was a no-op because the migration was
  already committed.
- **The frontend must render failure honestly.** `apiGet` returns a result wrapper instead of
  throwing, so `/health/db` returning 503 with a diagnostic body is displayed rather than
  hidden behind a generic error.
- Long-running verification (network migrations, pytest over the pooler, `npm run build`) must
  be launched as background processes with logs in `%TEMP%` — writing logs into the repo is
  what previously leaked `*.out`/`*.err` files into a commit.

### Next task
Phase 2 — the first real connector (OpenAlex), now fully unblocked by the verified API key.
`SourceConnector` interface, pagination, `429` back-off distinct from `400` (never retry a
400), inverted-index abstract reconstruction with null-checking, idempotent upsert keyed on
the OpenAlex work ID, job rows with counts and `error_log`, a CLI entrypoint, and tests
against a mocked HTTP layer.

`scripts/find_pooler_region.py` is kept in the repo: it documents how the region was found
and can re-verify the connection if the project ever moves.

---

## Phase — Sources expansion + Lens.org Patents connector (2026-09-21/22)

**Status: complete (verified)**

Objective: continue from the crashed session — wire the obtained Lens.org trial token
(Patent Search + Patent Aggregation APIs, approved Sep 21 → Oct 6 2026) into a real
connector, make the sources UI select among *all* connectors, and extend the CLI.

### Completed
- **Live API verification first** (project rule: verify before coding). Two probes with the
  trial token against `POST https://api.lens.org/patent/search`:
  - `Authorization: Bearer <token>` → 200 OK; quota headers observed:
    **10 requests/minute**, **1,000 requests/month**, **100,000 records/month**.
  - Response envelope is `{"total": ..., "data": [...]}` — records under **`data`**.
  - Field paths confirmed on the wire: `lens_id`, `jurisdiction`, `doc_number`, `kind`,
    `date_published`, `publication_type`, `biblio.invention_title[].text`,
    `biblio.parties.applicants[].extracted_name.value`, `abstract[].text`.
  - Offset pagination (`"from": 2`) verified; landing page
    `https://www.lens.org/lens/patent/{lens_id}` verified 200 (hyphenated id).
  - India lithium query: `total = 106` → then 1,274 with a broader battery query.
- `backend/app/services/ingestion/lens.py` — new `LensPatentConnector`:
  Elasticsearch-style bool query (`should` over title/abstract + optional
  `jurisdiction` term filter), `include` field projection, offset pagination capped at
  10,000, throttle floored at 6.5 s (trial quota 10 req/min — config cannot lower it),
  **HTTP 404 = "no results"** (documented Lens semantics → empty page, not an error),
  429 retryable with `x-rate-limit-retry-after-seconds` honoured, 400/401/403/415
  permanent, 5xx transient. Mapping: `document_type='patent'`,
  `patent_number = <jurisdiction>-<doc_number>` (e.g. `IN-202431039149`), `source_url`
  = public landing page, honest notes for missing abstract/applicant/date — nothing
  invented. Discovered empirically: the mapper and parser functions are shared utilities.
- `backend/app/core/config.py` + `.env` + `.env.example` — `LENS_API_TOKEN`,
  `LENS_REQUEST_INTERVAL_SECONDS=6.5` added and wired through Settings.
- `backend/app/services/ingestion/registry.py` — `lens` registered as the 7th source
  (between `semantic_scholar` and `arxiv`; label "Lens Patents",
  `document_type='patent'`, env var `LENS_API_TOKEN`), builder `country` →
  jurisdiction filter.
- `backend/app/tests/test_lens_connector.py` — 17 new tests (request shape, Bearer
  auth, envelope parsing, pagination stop, offset cap, mapping/provenance, missing
  abstract → note, 404-empty, 429 retry_after, permanent vs transient classification,
  throttle floor + sleep, query required). `test_new_connectors.py` updated 6 → 7 sources.
- `backend/app/workers/ingest.py` — CLI `--source` accepts every registry key
  (`SOURCE_KEYS`); dry-run prints the source, its idempotency filter/query and maps
  the first page; real runs compute `max_pages` from the page size.
- `frontend/src/app/sources/page.tsx` — the ingestion form now offers a real **source
  selector** (fed by `/api/v1/ingestion/sources` with per-source configured status,
  unconfigured options disabled and labelled) instead of the hardcoded OpenAlex-only
  form; a new **Connector catalog** table shows every source with configured/status
  and note; 503 errors surface the backend's "which env var is missing" message verbatim.
- `frontend/src/lib/types.ts` — `SourceStatusRow`, `IngestionSourcesResponse` types.
- `docs/DATA_SOURCES.md` — section 7 added with the full verified Lens.org contract.

### Verified tests (real output)
```
$ backend\.venv\Scripts\python.exe -m pytest app\tests\test_lens_connector.py app\tests\test_new_connectors.py -q
46 passed in 9.14s

$ live dry-run (real Lens API, IN jurisdiction, 1 request):
total upstream: 1274 | page records: 50
  id 030-642-849-299-850 | IN-202547075174 | 2025-09-05 | abstract: none (noted)
  id 063-229-537-064-153 | IN-202431039149 | 2024-05-31 | applicant JADAVPUR UNIV
```

### Decisions
- **Patent Search API now; Aggregation API later.** The trial covers both, but search
  is what ingestion needs; aggregation endpoints (`/patent/aggregate`) can be added to
  the same connector without a new credential.
- **6.5-second throttle floor is a connector invariant, not a tunable** — the trial's
  10 req/min is cumulative per minute and a runaway run would burn the 1,000-request
  monthly budget in under two hours.
- **404-as-empty is a Lens quirk worth a test** — most APIs treat 404 as a routing
  failure; here it is a documented "no results" and must not fail a job.
- **The frontend source selector is driven by the backend's live status endpoint** so a
  missing credential greys the option out with the exact variable name — the UI can
  never offer a run that would only end in a 503.

### Next task
Run a small real Lens ingestion through the API/CLI into Supabase and verify the
records + counters end-to-end; then continue the dashboard corrections and the
remaining UI-reference alignments from the prior session's plan (brand images under
`frontend/public/brand/`).

---

## Phase — EPO OPS second patent source (2026-09-22)

**Status: complete, with one live re-check outstanding (network outage)**

Objective: wire the EPO Open Patent Services consumer key/secret that was supplied
into a real second patent source, following the project's verify-before-coding rule.

### Completed
- **Live verification first.** OAuth2 client-credentials against
  `POST https://ops.epo.org/3.2/auth/accesstoken` with Basic key:secret returned
  **200** (`token_type: Bearer`, `expires_in: 1199`, `api_product_list: ["ops-prod"]`).
  CQL search returned **200** with `total-result-count=59025`; the
  `biblio,abstract` publication call returned **200** (21 KB) for `EP.4807797.A1`.
- **The load-bearing discovery:** an OPS *search* response contains **no title and
  no abstract** — only publication references (`country`/`doc-number`/`kind`). A
  second per-record call is therefore mandatory. A run of N records costs **1 + N**
  requests; this is documented in the connector, the registry note, the env file
  and `docs/DATA_SOURCES.md`, and is why the default page size is 25.
- `backend/app/services/ingestion/epo_ops.py` — new `EpoOpsConnector`:
  cached bearer token (one token per run, refreshed 60 s before expiry), CQL
  query builder (`(ti="…" or ab="…") and pn=<CC>`), search + `biblio,abstract`
  enrichment, XML parsing **from bytes** (the HTTP charset mojibaked `MATÉRIAU`
  into `MAT?RIAU`), English-title preference with a note when only a non-English
  title exists, IPCR classifications, docdb-based identifiers, and a refusal to
  store a titleless patent. Error classification: XML faults parsed (so a bad
  query reports `CLIENT.CQLSyntax`), 400/401/403/415 permanent, 5xx transient,
  429 retryable, and **404 treated as OPS's documented "empty result" on search**
  while a 404 publication is recorded `unavailable`.
- `backend/app/core/config.py` + `.env` + `.env.example` — `EPO_OPS_CONSUMER_KEY`,
  `EPO_OPS_CONSUMER_SECRET`, `EPO_OPS_REQUEST_INTERVAL_SECONDS`,
  `EPO_OPS_PAGE_SIZE` added and wired through Settings.
- `backend/app/services/ingestion/registry.py` — `epo_ops` registered as the 8th
  source (`document_type='patent'`, both env vars named in the spec, a builder
  that refuses a half-configured credential pair).
- `backend/app/services/ingestion/runner.py` — **bug fixed:** the job error log
  used `record.get("id")`, which is `null` for Lens (`lens_id`) and EPO
  (`doc_number`) records, so a failure there could not be investigated. Replaced
  with a `_record_hint()` lookup across the known upstream identifier keys.

- `backend/app/tests/test_epo_ops_connector.py` — 27 new tests using trimmed
  copies of the **real** captured XML (including the `ops:`/`exchange` namespace
  split and the de/fr/en title stack): CQL shape and quote-stripping, Basic-auth
  token request + caching proof, `1 + N` request-count proof, docdb URL
  construction, Range header, enrichment off-switch, English-title preference,
  missing abstract, malformed XML classified as permanent, titleless-record
  refusal, 404-as-empty (search) and 404-as-unavailable (publication), fault-code
  surfacing, permanent-vs-transient classification, throttle floor and sleep,
  page-size cap, and credential non-leakage in `describe_config`.
- `backend/app/tests/test_new_connectors.py` — registry assertions updated to
  eight sources, with `epo_ops` added to the dispatch test.
- `backend/app/workers/ingest.py` — `--country` help now names the EPO meaning;
  the CLI already accepts every registry key, so `--source epo_ops` works with no
  further change.
- `frontend/src/app/sources/page.tsx` — CLI hint now shows both patent sources and
  states EPO's per-record request cost. (The selector and connector-catalog table
  are driven by `/api/v1/ingestion/sources`, so EPO OPS appears with live status
  without further UI work.)
- `docs/DATA_SOURCES.md` — section 8 added with the full verified EPO contract,
  the XML paths, and the `1 + N` cost model.

### Verified tests (real output)
```
$ .venv\Scripts\python.exe -m pytest app\tests\test_epo_ops_connector.py app\tests\test_lens_connector.py app\tests\test_new_connectors.py app\tests\test_ingestion_runner.py app\tests\test_ingestion_api.py -q
74 passed, 21 skipped in 18.86s   <- skips are DB-backed tests: Supabase unreachable during the DNS outage

$ .venv\Scripts\python.exe "$env:TEMP\registry_check.py"
registered: ('openalex', 'semantic_scholar', 'lens', 'epo_ops', 'arxiv', 'cordis', 'data_gov_in', 'kaggle')
  OK  epo_ops   EPO OPS   -> patent
epo_ops connector: EpoOpsConnector
  cql   : (ti="lithium ion battery" or ab="lithium ion battery") and pn=EP
  config: {'page_size': 25, 'enrich': True, 'request_interval_seconds': 1.0, 'credentials_configured': True}

$ .venv\Scripts\python.exe -m app.workers.ingest --help
  --source {openalex,semantic_scholar,lens,epo_ops,arxiv,cordis,data_gov_in,kaggle}
```

### Two real bugs the new tests caught (both fixed in the connector)
1. **CQL quote-stripping left double spaces** — `lithium "ion" battery` produced
   `lithium  ion  battery` in the query string. Fixed by collapsing whitespace.
2. **Malformed XML escaped as an untyped parser error** — a payload that is not
   well-formed will never parse on a retry, so `parse_document` now raises
   `PermanentSourceError` naming the reason instead of leaking `ParseError`.

### Known issue / outstanding verification
* **DNS failed for every host mid-session** (`getaddrinfo` failed for
  `ops.epo.org`, `api.lens.org`, `api.openalex.org` and even
  `cloudflare-dns.com`), so the combined `(ti="…" or ab="…") and pn=EP` CQL
  expression could not be re-verified live after the first successful probes.
  The plain `ti="…"` search, both endpoints, the fault shape and the throttling
  header **were** verified live. If the combined expression is rejected, the run
  fails loudly with a permanent `CLIENT.CQLSyntax` error naming the code — it
  cannot silently return wrong data. Re-run
  `python -m app.workers.ingest --source epo_ops --query "lithium ion battery" --country EP --limit 2 --dry-run`
  once DNS is healthy to close this out.

### Decisions
- **Two patent sources, not one.** Lens covers the global corpus with a trial
  token that expires 2026-10-06; EPO OPS is a longer-lived, free (Fair use)
  complement with different coverage and rich IPCR classifications. Recording
  both with `document_type='patent'` keeps the platform's patent view honest —
  the `sources` table distinguishes them, so the UI can never imply one corpus.
- **Enrichment is on by default and its cost is documented, not hidden.** The
  alternative (search-only) would produce records with no title, which the schema
  and the project's no-invention rule both forbid.
- **A half-configured EPO credential pair is refused at build time.** OAuth2 needs
  both halves, so `source_status()` reports it as unconfigured and names *both*
  variables rather than failing later with a 401.
- **OPS data is used, not redistributed.** Records store metadata plus an
  Espacenet link and the EPO attribution string; no bulk raw downloads, per the
  OPS terms (Article 3.2) supplied with the credentials.
