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
| POST | `/api/v1/agent/runs/{id}/synthesize` | Grounded synthesis from retrieved docs only; persists `synthesis` on the run file; 404 unknown run; provider outage → HTTP 200 + `status=provider_unavailable` |
| GET | `/api/v1/agent/runs/{id}/synthesis` | Persisted synthesis or 404 if none yet |

## Run pointer files (`data/runs/`)

Each retrieve writes a small JSON pointer file under `data/runs/` (gitignored): query, filters, document **ids** (not full documents), `include_visualizations`, created_at, status. Phase 3 may add a `synthesis` key to the same file. Grouping, run detail, runs list, export, and synthesis read this file. The main platform database remains the only source of truth for evidence. No new tables.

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

## Result page notice (verbatim, Phase 3)

> What this result does NOT show: This page presents retrieved document metadata, database grouping counts, and synthesis generated from the retrieved documents only. It does not contain cross-source correlation narratives, generated diagrams, forecasts, or PDF/DOCX export. Those capabilities belong to later phases.

There is **no** "Download Report (PDF)" control anywhere in Agent. Export is "Export raw result (JSON)" only. There is no "confidence" percentage on synthesis.

## Synthesis (Phase 3)

`POST /api/v1/agent/runs/{id}/synthesize` builds a five-section synthesis (executive summary, key findings, techniques, institutions/sources, limitations) from **only** the run's retrieved documents, using the existing Intelligence Lab LLM provider (`app/services/rag/llm.py` — tokenharbor / `deepseek-v4.1-flash:free`). Max two provider calls (once + one JSON retry). Result is persisted under the run pointer file key `"synthesis"` (re-POST overwrites). `GET /api/v1/agent/runs/{id}/synthesis` returns the persisted object or 404 if none exists.

**Citation rule (service-enforced, not prompt-only):** every claim in `key_findings` and `techniques_identified` must carry at least one `[doc:<uuid>]` citation that resolves to a retrieved document id, or the claim is dropped. Unknown citation ids are removed and listed in `citation_validation.dropped`. A list section whose citations were all dropped is marked `insufficient_evidence` and rendered as a label, not fabricated content. Statuses: `synthesized`, `insufficient_evidence`, `unparsable_model_output`, `provider_unavailable` (HTTP 200 — never 5xx for a provider outage).

## Known data-coverage gap: technology entities

`by_technologies` is legitimately empty today: the `entities` table contains only `entity_type = "mineral"` rows (7 entities, 454 document links as of Phase 2). There are **no technology entities**. Phase 3 synthesis is mineral-centric for the same reason. Closing this is a data-coverage expansion (technology gazetteer + re-extraction), **not** a Phase 3 task — deferred to a later entity-coverage step. Reviewers should not be surprised by empty technology grouping or missing technology dimensions in synthesis.

## Historical Records proxy (temporary)

Historical checkbox enablement uses IL `list_patterns` total > 0 as a **proxy** for "historical documents exist". The Intelligent Layer has no documents-count endpoint. A future Tier 1 IL addition could expose `GET /api/v1/historical/counts` → `{documents, signals, entities, candidates}`. Until then, a positive pattern count is treated as "historical data present"; IL down → disabled with the real reason.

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
