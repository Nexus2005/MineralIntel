# Agent section

What the Agent section is, how it connects to the Intelligent Layer, and what Phase 1 deliberately does not do.

## What it is (and is not)

The **Agent** section hosts the standalone Intelligent Layer's capabilities: pattern-candidate review, agent-cycle inspection and manual triggering, and ingest-error inspection.

It is **not** the Intelligence Lab. The Intelligence Lab (`/lab`) is the main platform's research workspace (query, evidence retrieval, grounded synthesis, export) and is untouched by this integration. The two sections have distinct routes, titles, sub-navigation, and copy.

Target UI: a single wizard page (report-oriented). Phase 1 builds the connector and the review sub-routes only; the wizard is Phase 2 and requires the report pipeline so "View Report" is never a mock.

## Endpoint map

Main-platform proxy → Intelligent Layer:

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

Every successful proxy response includes a top-level `"_via": "intelligent_layer"` field so the frontend can prove the payload did not originate from the main platform database.

## Fail-soft behavior

- If `INTELLIGENT_LAYER_BASE_URL` is empty or the service is unreachable, agent routes return HTTP 503 with:

```json
{"error": {"code": "intelligent_layer_unreachable", "message": "...", "detail": "<actual error>"}}
```

- The Agent UI shows a page-level **Agent service unreachable** state with the real error message.
- The rest of the main platform (including Intelligence Lab) continues to work.
- No cached response, no fixture fallback, no stale data presented as live.

## Config flags

| Flag | Default | Meaning |
|---|---|---|
| `INTELLIGENT_LAYER_BASE_URL` | `http://localhost:8001` | Base URL of the standalone Intelligent Layer |
| `INTELLIGENT_LAYER_TIMEOUT_SECONDS` | `10` | HTTP timeout for client calls |

No credentials are exchanged. Both flags are documented in `.env.example`.

## Caching

**Phase 1 does not cache any Intelligent Layer response.** Every request is a live proxy call. Cache is a later phase.

## Manual-trigger disclaimer (exact UI text)

Wherever a cycle is triggered, the UI states verbatim:

> Manual cycle trigger. Continuous operation is a later phase.

Do not use "autonomous" or "L5" in this section.

## Scope notes

- Read-and-trigger only: no main-platform write into the Intelligent Layer database (PATCH pattern status and POST run-cycle are the only writes, and they go to the Intelligent Layer API).
- No LLM in the correlation path; displayed results are deterministic.
- Two-source rule: source count is shown on every candidate; candidates with fewer than two sources must not exist.
- No new database tables, no schema changes in the main platform for Phase 1.
- Target UI wizard: Phase 2. Docling/PaddleOCR parsing: Phase 3. Model training: not planned.
