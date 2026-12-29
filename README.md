<div align="center">

<img src="docs/assets/mineralintel-hero.png" alt="MineralIntel — Evidence-backed intelligence for India's critical-minerals ecosystem" width="100%" />

# MineralIntel

### Evidence-Backed Intelligence for India's Critical-Minerals Ecosystem

**CMiH 2026 · Problem Statement 02 — Smart Technology & Patent Tracker for Critical Minerals**

Cross-source discovery, verifiable provenance on every record, deterministic entity linking, a relational evidence graph, and citation-enforced AI synthesis across global and Indian research papers, patents, R&D projects, and public datasets.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](backend/app/main.py)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=next.js&logoColor=white)](frontend/package.json)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript&logoColor=white)](frontend/package.json)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%20%7C%2017%20%7C%2018-4169E1?style=flat-square&logo=postgresql&logoColor=white)](docker-compose.yml)
[![Supabase](https://img.shields.io/badge/Supabase-Postgres%20%26%20Storage-3ECF8E?style=flat-square&logo=supabase&logoColor=white)](ARCHITECTURE.md)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](frontend/package.json)
[![Data Sources](https://img.shields.io/badge/Verified_Connectors-8-167DFF?style=flat-square)](docs/DATA_SOURCES.md)

[Overview](#visual-showcase) · [Capabilities](#core-capabilities) · [Architecture](#system-architecture) · [Data Sources](#verified-data-connectors) · [API](#api-surface) · [Quickstart](#quickstart) · [Docs](#documentation)

</div>

---

> **Epistemic Boundary:** MineralIntel is **not** a mineral-deposit prediction system. It never treats patent filing locations or publication counts as evidence of ore deposits, and it never turns raw co-mentions into inferred collaborations. Every relationship carries its subject, predicate, object, evidence span, extraction method, confidence, and human review status.

---

## Why MineralIntel

Critical-minerals research and IP are scattered across incompatible silos — academic indexes, patent registries, R&D grant portals, and government statistical releases — each with its own identifier format, rate limit, license boundary, and missing-data quirks.

**MineralIntel** unifies these streams into a single, auditable **modular monolith** built around three non-negotiable engineering rules:

1. **Mandatory provenance.** Every imported record retains its source name, upstream record ID, canonical URL, retrieval timestamp, publication date, license/attribution note, and unmodified `raw_metadata` JSONB payload.
2. **Idempotent, versioned ingestion.** Re-running the same job creates zero duplicates and snapshots genuine upstream changes into `document_versions` via content hashing.
3. **Fail-soft, citation-enforced AI.** Grounded answers and multi-section syntheses must cite retrieved `[doc:<uuid>]` records verbatim — unsupported claims are stripped server-side, and provider outages degrade cleanly without breaking the platform.

---

## Visual Showcase

<p align="center">
  <img src="docs/assets/mineralintel-overview.png" alt="MineralIntel Connected Intelligence Overview" width="100%" />
</p>

<p align="center">
  <img src="docs/assets/mineralintel-pipeline.png" alt="MineralIntel 3-Stage Pipeline: Connect & Ingest, Analyse & Explore, Track & Act" width="100%" />
</p>

<p align="center">
  <img src="docs/assets/mineralintel-dashboard.png" alt="MineralIntel Executive Dashboard Concept" width="100%" />
</p>

> *The visuals above showcase MineralIntel's product vision, information architecture, and UI design concepts with illustrative sample figures. Inside the running application, every counter, chart, and table is backed by live PostgreSQL queries served through `/api/v1/metrics` and `/api/v1/analytics/*`.*

---

## Core Capabilities

| Capability | What It Does | Key Engineering Detail |
|---|---|---|
| **Multi-Source Ingestion** | Pulls scholarly works, patents, R&D projects, government reports, and dataset catalogs into one normalized schema | **8 registered connectors** behind a unified `SourceConnector` registry with typed `Permanent` / `Transient` / `RateLimited` error handling and per-record savepoints |
| **Full-Text Search & Provenance** | Searches titles and reconstructed abstracts with type, year, and source filters, sorting, and pagination | PostgreSQL **stored generated `tsvector`** column + **GIN index** (`websearch_to_tsquery` + `ts_rank`), zero trigger drift |
| **Deterministic Entity Linking** | Links records to canonical entities (minerals, aliases) without LLM drift | Gazetteer dictionary matching with whole-word boundaries, stop-form exclusion for ambiguous element symbols (`li`, `co`, `sn`), and verbatim `evidence_text` spans |
| **Relational Evidence Graph** | Traverses entity neighborhoods and manages curated relationships | Every edge stores evidence link, `extraction_method`, confidence, and `review_status` (defaulting inferred links to `needs_review`) — no Neo4j overhead at MVP |
| **Grounded AI Assistant** | Answers natural-language questions from the indexed corpus only | Validated `[doc:<uuid>]` citations against retrieved IDs; explicit `answered`, `insufficient_evidence`, `ai_unavailable`, and `error` states |
| **Agent Workspace & Synthesis** | Guided retrieval wizard + SQL `GROUP BY` bucketing + 5-section citation-enforced synthesis | File-backed run pointers (`data/runs/`), **service-enforced citation dropping** (not prompt-only), plus live fail-soft proxy to the standalone Intelligent Layer |
| **Analytics, Gaps & Global Map** | Trend timelines, coverage disclosures, combination heatmaps, overlap views, and country distribution | Dedicated `/api/v1/analytics/*` and `/api/v1/gaps/*` endpoints; interactive map built with `d3-geo`, `topojson-client`, and `world-atlas` |
| **Alerts & Research Sessions** | Saved watchlists with live check triggers and persistent Intelligence Lab workspaces | Backed by dedicated `alerts`, `research_sessions`, and `research_evidence` tables (Alembic-migrated) |
| **Operations & Content Layer** | Source catalog with credential status before run time, job history, and editable media/site content | Supabase Storage-backed media proxy + `site_contents` table with bulk updates and export |

---

## System Architecture

MineralIntel intentionally adopts a **modular monolith**: one FastAPI backend with cleanly bounded modules, one PostgreSQL database, and one Next.js App Router frontend. No premature microservices, Kubernetes, Redis, or separate graph/vector databases.

```mermaid
flowchart TB
    subgraph Client["Frontend — Next.js 16 + React 19 + Tailwind v4"]
        UI["20+ App Router Views<br/>Dashboard · Search · Graph · Map<br/>Trends · Gaps · Lab · Agent · Sources"]
    end

    subgraph API["Backend — FastAPI Modular Monolith (/api/v1)"]
        Routers["14 REST Router Modules<br/>health · records · ingestion · entities · graph<br/>analytics · gaps · catalog · assistant · research<br/>agent · alerts · site_content · media"]
        Services["Domain Services<br/>Ingestion Registry · Normalization & Dedupe<br/>Dictionary Entity Linker · FTS Search<br/>Graph Traversal · Grounded RAG & Wizard"]
        Workers["CLI Workers<br/>python -m app.workers.ingest<br/>python -m app.workers.extract_entities"]
    end

    subgraph Data["Persistence — PostgreSQL (Supabase 17.6 / Docker PG15)"]
        DB[("13 Domain Tables<br/>Provenance · Raw JSONB · Versions<br/>Generated tsvector + GIN · Relational Edges<br/>Jobs · Alerts · Research Sessions")]
        Storage[("Supabase Storage<br/>Media & Document Assets")]
    end

    subgraph External["External Evidence & Optional Services"]
        Sources["8 Verified Connectors<br/>OpenAlex · Semantic Scholar · Lens · EPO OPS<br/>arXiv · CORDIS · data.gov.in · Kaggle"]
        LLM["Optional OpenAI-Compatible LLM<br/>tokenharbor (deepseek-v4.1-flash)"]
        IL["Optional Intelligent Layer (:8001)<br/>Historical Patterns · Cycles · Errors"]
    end

    UI -->|HTTPS / JSON| Routers
    Routers --> Services
    Services --> DB
    Workers --> Services
    Routers --> Storage
    Services -->|Throttled + Typed Retries| Sources
    Services -.->|Fail-Soft| LLM
    Routers -.->|Live Proxy · Fail-Soft 503| IL
```

### Stack Decisions

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend** | Next.js 16.3, React 19, TypeScript 5, Tailwind CSS v4, `d3-geo` | Typed App Router workspace with live DB-backed views and interactive geospatial rendering |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic | Strict contract validation, clean modular separation, reproducible migrations |
| **Database** | Supabase PostgreSQL 17.6 (IPv4 pooler) · Local Docker PG15 fallback | Provenance JSONB, native FTS (`tsvector` + GIN), `NULLS NOT DISTINCT`, and relational edges in one engine |
| **Object Storage** | Supabase Storage (HTTPS, server-side key only) | Media library and captured document assets without exposing secrets to the browser |
| **Ingestion** | `httpx` + unified `SourceConnector` registry | Live-verified upstream contracts with enforced rate limits and idempotent job lifecycle |
| **AI Layer** | Pluggable OpenAI-compatible gateway (`tokenharbor.ai`) | Strictly optional — core search, graph, analytics, and ingestion work without an LLM key |
| **Testing** | Pytest (25 test modules) · Vitest · Next.js build type-check | Offline unit tests + live DB integration tests + `scripts/e2e_check.py` smoke verifier |

---

## Verified Data Connectors

Every connector is live-verified against the real upstream API before coding (full contract notes in [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md)). Missing credentials disable the source gracefully in `/api/v1/ingestion/sources` and name the exact environment variable required.

| Key | Source | Document Type | Auth | Built-in Guardrails & Verified Upstream Quirks |
|---|---|---|---|---|
| `openalex` | **OpenAlex** | `paper` | `OPENALEX_API_KEY` *(free key required since Feb 2026)* | Cursor pagination; inverted-index abstract reconstruction; null-checks missing abstracts; closed-access works store metadata & URL only |
| `semantic_scholar` | **Semantic Scholar** | `paper` | `SEMANTIC_SCHOLAR_API_KEY` | Enforces `1.1s` interval to stay inside approved 1 req/sec cumulative quota |
| `lens` | **Lens.org Patents** | `patent` | `LENS_API_TOKEN` *(Bearer)* | **6.5s throttle floor** (trial: 10 req/min, 1,000/mo); offset cap 10,000; treats HTTP `404` as documented *empty result* |
| `epo_ops` | **EPO OPS** | `patent` | `EPO_OPS_CONSUMER_KEY` + `SECRET` *(OAuth2)* | Cached bearer token; XML parsed from raw bytes (avoids charset mojibake); **`1 + N` request cost** (`search` returns refs only, requires `biblio,abstract` enrichment) |
| `arxiv` | **arXiv** | `paper` | *None required* | Mandatory `>= 3.0s` polite delay + contact email in `User-Agent` |
| `cordis` | **CORDIS (EU R&D)** | `project` | *Optional* (`CORDIS_API_KEY`) | Public JSON search for EU-funded projects, objectives/teasers, and participant metadata |
| `data_gov_in` | **data.gov.in** | `report` | `DATA_GOV_IN_API_KEY` + `RESOURCES` | Government of India mineral royalty and production statistics across configured resource UUIDs |
| `kaggle` | **Kaggle** | `dataset` | `KAGGLE_API_TOKEN` *(or `~/.kaggle/access_token`)* | Dataset catalogue entries (metadata + canonical link, not raw contents) |

> **Data Licensing Rule:** MineralIntel stores **metadata, reconstructed open abstracts where provided, and canonical links** — it does **not** redistribute closed-access full text or bulk patent downloads.

---

## Database Schema & Provenance Guarantees

Managed by **Alembic** (5 versioned migrations, verified clean with `alembic check`):

| Domain | Tables (13 total) | Integrity Guarantees |
|---|---|---|
| **Ingestion & Provenance** | `sources`, `ingestion_jobs`, `documents`, `document_versions` | `UNIQUE (source_id, source_record_id)` prevents duplicate records; partial unique index on `ingestion_jobs.idempotency_key WHERE status IN ('queued','running')` blocks concurrent duplicates while allowing re-runs; reconciling `fetched = created + updated + unchanged + failed` counters |
| **Knowledge & Graph** | `entities`, `document_entities`, `entity_relationships`, `relationship_evidence` | `UNIQUE (entity_type, normalized_name)` deduplicates nodes; PostgreSQL 15+ `NULLS NOT DISTINCT` prevents duplicate links on null locations; verbatim `evidence_text` + `evidence_location` on every mention |
| **Research & Monitoring** | `research_sessions`, `research_evidence`, `alerts` | Saved Intelligence Lab workspaces with linked evidence records and configurable watchlist checks |
| **Platform & Audit** | `audit_logs`, `site_contents` | Operational audit trail and editable content/media mapping |

All `create_engine` calls enforce `connect_timeout=10` so dropped network paths fail fast instead of hanging indefinitely.

---

## Application Views (Next.js App Router)

| Category | Routes | Purpose |
|---|---|---|
| **Discovery** | `/dashboard`, `/search`, `/documents/[id]`, `/sources` | Live metrics overview, FTS with filters & deep links, full provenance & raw JSONB inspection, source catalog & ingestion runner |
| **Intelligence & Analysis** | `/graph`, `/map`, `/trends`, `/gaps`, `/entities`, `/lab`, `/assistant` | Evidence graph explorer, global `d3-geo` map, publication/patent trends, gap & overlap heatmaps, entity browser, Intelligence Lab, grounded RAG Q&A |
| **Agent Workspace** | `/agent`, `/agent/runs/[id]`, `/agent/patterns`, `/agent/patterns/[id]`, `/agent/cycles`, `/agent/errors` | Multi-source retrieval wizard, SQL grouping, 5-section citation-enforced synthesis, raw JSON export, and Intelligent Layer inspection |
| **Catalogs** | `/minerals`, `/technologies`, `/organisations`, `/papers`, `/patents`, `/projects` | Focused entity and document-type browse views |
| **Platform** | `/alerts`, `/about`, `/admin`, `/login` | Watchlists & alert checks, methodology/scope disclosure, media & site content admin, auth shell |

---

## API Surface

Full interactive OpenAPI docs are available at **`http://127.0.0.1:8000/docs`** when running.

| Group | Base Endpoints (`/api/v1`) |
|---|---|
| **Health** | `GET /health` · `GET /health/db` *(informative HTTP 503 when DB is unreachable)* |
| **Records & Search** | `GET /search` · `GET /documents/{id}` · `GET /sources` · `GET /metrics` |
| **Ingestion** | `GET /ingestion/sources` · `GET /ingestion/jobs` · `POST /ingestion/run` *(202 / 409 on active duplicate)* |
| **Entities & Catalog** | `GET /entities` · `GET /entities/{id}` · `GET /entities/{id}/documents` · `GET /minerals` · `GET /technologies` · `GET /organisations` · `GET /catalog/{id}` |
| **Evidence Graph** | `GET/POST /graph/relationships` · `GET /graph/relationships/{id}` · `PATCH .../status` · `GET /graph/entities/{id}/neighborhood` |
| **Analytics & Gaps** | `GET /overview` · `GET /facets` · `GET /coverage` · `GET /trends` · `GET /map/countries` · `GET /gaps` · `GET /gaps/heatmap` · `GET /gaps/combinations` · `GET /gaps/overlaps` |
| **AI Assistant & Lab** | `POST /assistant/ask` · `GET/POST /research/sessions` · `GET/DELETE /research/sessions/{id}` |
| **Agent & IL Proxy** | `POST /agent/retrieve` · `GET /agent/wizard-config` · `GET /agent/runs` · `GET /agent/runs/{id}` · `.../grouping` · `.../export` · `POST/GET .../synthesize` · `GET /agent/{health,version,patterns,cycles,errors}` |
| **Alerts & Ops** | `GET/POST /alerts` · `GET/PATCH/DELETE /alerts/{id}` · `POST /alerts/{id}/check` · `GET/PUT /site-content` · `GET/POST/DELETE /media` |

---

## Quickstart

### One-Command Runner (Windows / PowerShell)

All operations are orchestrated from the project root by [`run.ps1`](run.ps1) (with `run.cmd` as a `cmd.exe` wrapper). It detects port collisions, cleans up process trees on stop (`taskkill /T`), waits for live health checks before declaring success, and reports DB 503 bodies transparently.

```powershell
# 1. First-time setup (venv, Python & npm deps, .env, frontend/.env.local)
.\run.ps1 setup

# 2. Apply migrations & verify schema matches SQLAlchemy models
.\run.ps1 migrate

# 3. Start backend + frontend and wait until both respond
.\run.ps1              # foreground (Ctrl+C to stop)
.\run.ps1 dev -Detach  # background (idempotent)

# 4. Inspect live health, DB version, and indexed counts
.\run.ps1 status
```

Open:
- **Web App:** `http://localhost:3000`
- **Interactive API Docs:** `http://127.0.0.1:8000/docs`

### Common Operational Commands

```powershell
.\run.ps1 test                                                        # Backend pytest + frontend build/type-check
.\run.ps1 e2e                                                         # End-to-end API smoke check (scripts/e2e_check.py)
.\run.ps1 ingest -- --source openalex --query "lithium extraction" --country IN --limit 25 --dry-run
.\run.ps1 ingest -- --source epo_ops  --query "lithium ion battery" --country EP --limit 10 --dry-run
.\run.ps1 extract -- --seed-minerals --all                            # First-time mineral gazetteer seed + entity linking
.\run.ps1 logs                                                        # Tail backend & frontend logs
.\run.ps1 stop                                                        # Stop servers and clear stale port listeners
```

### Database Options

1. **Local offline fallback (recommended for first try):**
   ```powershell
   docker compose up -d db
   ```
   Starts PostgreSQL 15 on host port **`5433`** (avoiding collisions with any native Postgres on `5432`). Set in `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://mineralintel:mineralintel@127.0.0.1:5433/mineralintel
   ```
2. **Supabase PostgreSQL (primary cloud setup):**
   Use the **Supavisor IPv4 Session Pooler** (port `5432`), username `postgres.<project-ref>`, and percent-encode special characters in the password (e.g. `@` → `%40`). Direct `db.<ref>.supabase.co` hosts are IPv6-only on many networks. Run `scripts/find_pooler_region.py` if you need to discover your project's pooler region.

### Manual Setup (Linux / macOS / Two Terminals)

```bash
cp .env.example .env   # fill DATABASE_URL and any source API keys you plan to use

# Backend (must run uvicorn from backend/)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head && alembic check
uvicorn app.main:app --reload --port 8000

# Frontend
cd ../frontend
npm install
echo "NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000" > .env.local
npm run dev
```

### Verification & Testing

```bash
# Backend test suite (25 test modules — DB integration tests auto-skip if unreachable)
cd backend && pytest -q

# Frontend tests & production build (type-checks all routes)
cd frontend && npm test && npm run build

# Live environment & quota pre-flight check
python scripts/verify_environment.py
```

---

## Engineering Notes & Known Limitations

Transparency is part of the design. Current intentional MVP boundaries and known gaps:

- **In-process background ingestion:** `POST /api/v1/ingestion/run` runs in a background thread with its own DB session (no Redis/Celery at MVP). If the server restarts mid-run, that row can remain `running`. Use `python -m app.workers.ingest` for large, durable backfills.
- **Technology entity coverage:** Current seeded entity linking is mineral-centric; technology-entity gazetteer expansion and re-extraction remain a planned coverage step, so `by_technologies` grouping honestly reports empty rather than fabricating tags.
- **EPO OPS live query re-check:** The connector is unit-tested against captured real XML payloads and live-probed for OAuth2/search/biblio, with a documented `1 + N` per-record request cost.
- **Optional external services:** LLM synthesis (`tokenharbor.ai`) and the Intelligent Layer proxy (`:8001`) are optional. If unavailable, endpoints return explicit status payloads (`ai_unavailable` / `provider_unavailable` / HTTP `503` with cause) while the rest of the application stays operational.
- **Secrets hygiene:** Never commit `.env`, `frontend/.env.local`, or API keys. Only `.env.example` belongs in version control.

---

## Repository Structure

```text
MineralIntel/
├── backend/
│   ├── alembic/                  # 5 versioned schema migrations
│   └── app/
│       ├── api/v1/               # 14 FastAPI router modules (incl. agent/)
│       ├── core/                 # pydantic-settings config, SQLAlchemy engine & sessions
│       ├── models/               # 13 SQLAlchemy ORM models
│       ├── repositories/         # DB access, idempotent upsert, FTS queries
│       ├── schemas/              # Pydantic v2 request/response contracts
│       ├── services/             # ingestion (8 connectors), entity_linking, graph, rag,
│       │                         #   processing, search, intelligent_layer, agent_wizard
│       ├── workers/              # CLI entrypoints: ingest.py, extract_entities.py
│       └── tests/                # 25 pytest modules (unit + live integration)
├── frontend/
│   ├── public/                   # Brand assets & media
│   └── src/
│       ├── app/                  # 20+ Next.js App Router pages
│       ├── components/           # AppShell, navigation, login, feature components
│       └── lib/                  # Typed API client & domain types
├── data/                         # samples/ (dev-only) and fixtures/ (tests)
├── docs/
│   ├── assets/                   # README visual showcase images
│   ├── AGENT.md                  # Agent section, wizard & synthesis specification
│   └── DATA_SOURCES.md           # Live-verified contracts for all 8 external sources
├── scripts/                      # verify_environment, e2e_check, find_pooler_region, probes
├── ARCHITECTURE.md               # Locked MVP stack, invariants & design rationale
├── PROGRESS.md                   # Persistent build & verification log
├── docker-compose.yml            # Local PostgreSQL 15 fallback (port 5433)
└── run.ps1 / run.cmd             # Unified single-command operational runner
```

---

## Documentation

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Modular monolith design, entity linking rules, locked stack, and environment constraints
- [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) — Live-verified API contracts, quotas, quirks, and licensing notes for every connector
- [`docs/AGENT.md`](docs/AGENT.md) — Agent workspace, Intelligent Layer proxy, run pointer files, and citation-enforced synthesis
- [`PROGRESS.md`](PROGRESS.md) — Chronological engineering log with real command outputs and root-cause bug fixes

---

<div align="center">

Built for **CMiH 2026 — Problem Statement 02: Smart Technology & Patent Tracker for Critical Minerals**

*Real sources. Auditable provenance. Honest evidence.*

</div>
