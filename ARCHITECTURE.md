# ARCHITECTURE — MineralIntel

## Pattern

**Modular monolith.** One FastAPI backend with clearly separated modules, one PostgreSQL
database, one frontend. No microservices, no Neo4j, no Redis, no Kubernetes at MVP stage.

```
Next.js (functional, not beautified)
        │  HTTPS / JSON
FastAPI  ──  REST · validation · provenance · search
   ├── ingestion connectors     (OpenAlex first, verified)
   ├── processing               (normalize · dedupe · parse)
   ├── entity linking           (extract · resolve · evidence spans)
   ├── search                   (PostgreSQL FTS baseline)
   ├── graph                     (relational edges, bounded depth)
   └── rag                       (optional; app must work without it)
        │
PostgreSQL 18  (records · entities · evidence · FTS · raw JSONB)
        │
External evidence sources: OpenAlex (verified) · Crossref (partially verified) · CSV imports
```

## Operational entry point

A single runner at the project root drives everything, so no component has to be started
by hand and no path is assumed:

```
run.ps1   (run.cmd wraps it for cmd.exe / double-click)
  setup · migrate · dev · start · stop · status · test · logs · ingest · extract · help
```

State lives in `.run/` (pid files + logs, gitignored). Two behaviours are deliberate
because they caused real failures during development:

- It **refuses to start a second server** when a port is occupied and reports the pid
  holding it — a stale uvicorn once served old code while appearing "running".
- `stop` kills the **process tree** (`taskkill /T`), because `uvicorn --reload` and
  `next dev` both spawn children that otherwise survive as orphans.

External commands go through `Invoke-Native`, which scopes `$ErrorActionPreference` to
`Continue` for the duration of the call: alembic logs to **stderr**, and under a global
`Stop` preference PowerShell treats that as a terminating `NativeCommandError`.

## Entity linking (Phase 5)

Entities are extracted by **dictionary matching**, not an LLM, so every link is
reproducible and carries verbatim evidence:

- The gazetteer is the `entities` table itself: canonical names + `aliases`,
  longest surface form first, case-insensitive whole-word boundaries, ambiguous
  element symbols (`li`, `co`, `sn`, …) excluded as stop forms.
- Every `document_entities` row stores the verbatim span (`evidence_text`),
  where it came from (`evidence_location` = `title` | `abstract`),
  `extraction_method = 'dictionary'`, `mention_type = 'explicit'`, and a
  per-type confidence prior (mineral 0.9 → institution/project 0.7).
- Links are unique per `(document, entity, field)`; a document mentioning
  lithium five times in one abstract yields **one** link whose evidence is the
  first span. Same-transaction duplicates are caught by scanning `session.new`
  (the session runs `autoflush=False`, so a SELECT alone cannot see pending
  inserts — this produced a real `UniqueViolation` before the fix).
- Extraction runs over `pending` documents only and marks them `processed`; a
  mention count of zero is an honest zero, not an error.

## Stack (locked for MVP)

| Layer | Choice |
|---|---|
| Frontend | Next.js + TypeScript + Tailwind (minimal) |
| Backend | Python 3.11 + FastAPI + Pydantic v2 |
| ORM / migrations | SQLAlchemy 2.x + Alembic |
| Database | Supabase PostgreSQL 17.6 via IPv4 pooler (local Docker PG15 on 5433 as fallback) |
| Search | PostgreSQL full-text (`tsvector`, `ts_rank`) |
| Graph | Relational edge tables + adjacency queries |
| Jobs | DB-backed job table + worker process |
| AI | Pluggable LLM provider (tokenharbor `deepseek-v4.1-flash`); app fully usable without it |
| Tests | Pytest (backend, 97 tests) + Next.js build/type-check (frontend) |

Rejected at MVP: Neo4j, Redis, Kubernetes, vector DBs, microservices, GraphQL.

## Core data-model principles

1. **Provenance is mandatory.** Every imported record keeps source name, source record ID,
   original URL, retrieval timestamp, publication date, license/attribution, raw metadata
   (`raw_metadata` JSONB) and processing status.
2. **Similarity ≠ relationship.** Two documents mentioning the same mineral do not imply
   collaboration, deposit or commercial link. No edge is created from co-mention alone.
3. **Every relationship carries**: subject, predicate, object, evidence document, evidence
   span, extraction method, confidence, review status. Inferred/rule-based links default to
   `review_status = 'needs_review'`.
4. **No redistributed full text.** We store metadata and a link to the original source. Where
   full text is not openly available we store no text (verified: OpenAlex closed works report
   `has_fulltext=false`).

## Repository layout

```
backend/app/
  main.py                 FastAPI app factory, CORS
  core/config.py          pydantic-settings (env + .env)
  api/v1/health.py        health endpoints
  models/                 SQLAlchemy models            (Phase 1)
  schemas/                Pydantic request/response     (Phase 1+)
  repositories/           DB access layer              (Phase 1+)
  services/ingestion/     SourceConnector + OpenAlex   (Phase 2)
  services/processing/    normalize, dedupe, parse     (Phase 3)
  services/entity_linking/ dictionary gazetteer match (Phase 5)
  services/search/        FTS queries                  (Phase 4)
  services/graph/         edge traversal               (Phase 8)
  services/rag/           retrieval + citation checks  (Phase 8)
  workers/                job runner + CLI entrypoints (ingest, extract_entities)
  tests/                  pytest
```

## Environment facts that shape the build

Verified on this machine — see `docs/DATA_SOURCES.md` for source evidence.

- **OpenAlex API key is required** (free): the `mailto` polite pool was retired Feb 2026.
- **Abstracts are frequently absent** and delivered as an inverted index → always null-check
  and reconstruct; never assume searchable abstract text.
- **Full text is unavailable** for closed records → cite source URLs, store no body text.
- The local dev database is a **Docker PostgreSQL 15 container on host port 5433**
  (`docker compose up -d db`), verified `Up (healthy)`. Port 5433 is used deliberately: the
  native PostgreSQL 18 service already owns 5432. Native 18 also works if its superuser
  password is known.
- **Supabase direct database connections are impossible from this machine.** The
  `db.<ref>.supabase.co` host is **IPv6-only** and there is no IPv6 route here
  (`WinError 10051 network is unreachable`). Use the Supavisor **pooler** over IPv4
  (username `postgres.<project-ref>`, region copied from the dashboard). Supabase **Storage**
  *is* reachable over HTTPS and is the chosen object store for captured documents; its secret
  key is server-side only and must never reach the browser.
- **Every `create_engine` sets `connect_timeout=10`.** A host that silently drops packets
  otherwise hangs the process inside psycopg's `select()` rather than failing fast — this was
  observed, and diagnosed with `faulthandler.dump_traceback_later`.
- **Full-text search is a stored generated column** (`search_vector ... GENERATED ALWAYS AS
  to_tsvector(...) STORED`) plus a GIN index, so PostgreSQL maintains it with no trigger code.
- Windows PowerShell **5.1**: bash heredocs (`<<'EOF'`) and brace expansion (`{a,b}`) are
  syntax errors. File creation must use the editor/`Set-Content` with an explicit BOM-free
  UTF-8 encoding — `Set-Content -Encoding utf8` writes a **BOM** (`EF BB BF`), which corrupts
  `.gitignore` first lines and JSON config files.