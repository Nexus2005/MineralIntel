# Agent section

What the Agent section is, how it connects to the Intelligent Layer, what the Phase 2 wizard does, and what neither phase delivers.

## What it is (and is not)

The **Agent** section hosts the standalone Intelligent Layer's capabilities (pattern-candidate review, agent-cycle inspection and manual triggering, ingest-error inspection) plus the Phase 2 **wizard**: real full-text retrieval and database grouping over the main platform corpus.

It is **not** the Intelligence Lab. The Intelligence Lab (`/lab`) is the main platform's research workspace (query, evidence retrieval, grounded synthesis, export) and is untouched by this integration. The two sections have distinct routes, titles, sub-navigation, and copy.

**Sidebar order:** Agent is placed immediately after Intelligence Lab. Search remains at position 2.

Phase 1 built the connector and review sub-routes. Phase 2 built the wizard UI (`/agent`), retrieval, grouping, and the result page (`/agent/runs/{id}`). Synthesis prose, LLM calls, charts, and PDF/DOCX export are **not** in Phase 2.

## Routes

| Route | Purpose |
|---|---|
| `/agent` | Wizard: query, sources, depth/time/max, run button, status, stepper, recent runs. Tab strip: Run Agent \| Patterns \| Cycles \| Errors |
| `/agent/patterns` | Pattern candidates (IL proxy) |
| `/agent/cycles` | Cycle logs + manual trigger (IL proxy) |
| `/agent/errors` | Ingest errors (IL proxy) |
| `/agent/runs/{id}` | Result: documents table, grouping tables, "What this result does NOT show", re-run, Export raw result (JSON). **No PDF button.** |

## Endpoint map

Main-platform proxy → Intelligent Layer (`_via: intelligent_layer`):

| Method | Main platform | Intelligent Layer |
|---|---|---|
| GET | `/api/v1/agent/health` | `GET /api/v1/health` (+ `reachable` flag) |
| GET | `/api/v1/agent/version` | `GET /api/v1/version` |
| GET | `/api/v1/agent/patterns` | `GET /api/v1/historical/patterns` |
| GET | `/api/v1/agent/patterns/{id}` | `GET /api/v1/historical/patterns/{id}` |
| PATCH | `/api/v1/agent/patterns/{id}` | `PATCH /api/v1/historical/patterns/{id}` |
| GET | `/api/v1/agent/cycles` | `GET /api/v1/agent/cycle-logs` |
| POST | `/api/v1/agent/cycles/run` | `POST /api/v1/agent/run-cycle` |
| GET | `/api/v1/agent/errors` | `GET /api/v1/historical/ingest-errors` |

Phase 2 main-platform routes (`_via: main_platform`):

| Method | Path | Behavior |
|---|---|---|
| POST | `/api/v1/agent/retrieve` | FTS + filters; writes `data/runs/{run_id}.json` pointer file; empty `documents` is success, not an error; malformed body → 400 |
| GET | `/api/v1/agent/runs?limit=` | List pointer files, `created_at` desc; default 10, max 50 |
| GET | `/api/v1/agent/runs/{id}` | Pointer metadata + documents rehydrated by id |
| GET | `/api/v1/agent/runs/{id}/grouping` | Real `GROUP BY` counts over the run's document ids; unknown run → 404 |
| GET | `/api/v1/agent/runs/{id}/export` | Pointer file + grouping snapshot (JSON download) |
| GET | `/api/v1/agent/wizard-config` | Per-source enablement + counts; Historical Records needs Intelligent Layer |

## Run pointer files (`data/runs/`)

Each retrieve writes a small JSON pointer file under `data/runs/` (gitignored): query, filters, document **ids** (not full documents), `include_visualizations`, created_at, status. Grouping, run detail, runs list, and export read this file. The main platform database remains the only source of truth for evidence. No new tables.

## Retrieve body (Phase 2)

```json
{
  "query": "1..500 chars",
  "sources": ["paper", "patent", "project", "report", "dataset", "historical"],
  "depth": "quick|standard|deep",
  "time_range": "1y|5y|10y|all",
  "max_documents": 1..500,
  "include_visualizations": true
}
```

Depth ranking windows: quick = top 25, standard = top 100, deep = top `max_documents`. Wizard labels map to `document_type` values (`Research Papers` → `paper`, etc.). Historical is Intelligent Layer–only and is not filtered as a main-platform `document_type`.

## Grouping

`grouping_method: "postgres_group_by"`. Buckets: `by_document_type`, `by_year` (null date → `"unknown"`), `by_source`, `by_mineral`, `by_technologies`. Counts are real SQL aggregates over the run's ids only.

## Result page notice (verbatim)

> What this result does NOT show: This page presents only retrieved document metadata and database grouping counts. It does not contain synthesized findings, narrative conclusions, recommendations, trend charts, forecasts, or any LLM-generated analysis. Those capabilities belong to later phases.

There is **no** "Download Report (PDF)" control anywhere in Agent. Export is "Export raw result (JSON)" only.

## Fail-soft behavior

- If `INTELLIGENT_LAYER_BASE_URL` is empty or the service is unreachable, **proxy** agent routes return HTTP 503 with:

```json
{"error": {"code": "intelligent_layer_unreachable", "message": "...", "detail": "<actual error>"}}
```

- The wizard status card shows **Agent service unreachable** with the real error message. Main-platform retrieve/runs/grouping still work (`_via: main_platform`).
- The rest of the main platform (including Intelligence Lab) continues to work.
- No cached IL response, no fixture fallback, no stale data presented as live.

## Config flags

| Flag | Default | Meaning |
|---|---|---|
| `INTELLIGENT_LAYER_BASE_URL` | `http://localhost:8001` | Base URL of the standalone Intelligent Layer |
| `INTELLIGENT_LAYER_TIMEOUT_SECONDS` | `10` | HTTP timeout for client calls |

No credentials are exchanged. Both flags are documented in `.env.example`.

## Caching

**No Intelligent Layer response is cached.** Proxy calls are live. Run pointer files are durable state, not a cache of upstream bodies.

## Manual-trigger disclaimer (exact UI text)

Wherever a cycle is triggered, the UI states verbatim:

> Manual cycle trigger. Continuous operation is a later phase.

Do not use "autonomous" or "L5" in this section.

## Scope notes

- Read-and-trigger only for IL: no main-platform write into the Intelligent Layer database (PATCH pattern status and POST run-cycle are the only writes, and they go to the Intelligent Layer API).
- Phase 2 retrieve/grouping/write-pointer are main-platform only (`_via: main_platform`).
- No LLM in the retrieval or grouping path; counts are deterministic SQL.
- Two-source rule: source count is shown on every candidate; candidates with fewer than two sources must not exist.
- No new database tables, no schema changes in the main platform for Phase 1 or Phase 2.
- Phase 2 hard no: synthesis prose, LLM calls, charts, PDF/DOCX export, new IL tables, Intelligence Lab changes.
- Synthesis layer (prose from evidence): Phase 3. Docling/PaddleOCR parsing: later. Model training: not planned.
