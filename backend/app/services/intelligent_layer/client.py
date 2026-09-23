"""HTTP client for the standalone Intelligent Layer (port 8001).

Read-and-trigger only. Every failure is typed and re-raised; this module never
fabricates a success body. The Intelligent Layer remains the source of truth
for its own state.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings


class IntelligentLayerError(Exception):
    """Base class for every Intelligent Layer transport/API failure."""

    def __init__(self, message: str, *, detail: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or message


class IntelligentLayerUnreachableError(IntelligentLayerError):
    """Connection failed, timed out, or the base URL is not configured."""


class IntelligentLayerClientError(IntelligentLayerError):
    """Upstream returned 4xx."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        body: Any = None,
        detail: str = "",
    ) -> None:
        super().__init__(message, detail=detail)
        self.status_code = status_code
        self.body = body


class IntelligentLayerServerError(IntelligentLayerError):
    """Upstream returned 5xx."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        body: Any = None,
        detail: str = "",
    ) -> None:
        super().__init__(message, detail=detail)
        self.status_code = status_code
        self.body = body


def _base_url() -> str:
    return (settings.intelligent_layer_base_url or "").rstrip("/")


def _timeout() -> httpx.Timeout:
    return httpx.Timeout(settings.intelligent_layer_timeout_seconds)


def _raise_for_status(response: httpx.Response) -> Any:
    try:
        body = response.json()
    except Exception:  # noqa: BLE001 - non-JSON body is still useful as text
        body = response.text

    if response.is_success:
        return body

    detail = ""
    if isinstance(body, dict):
        detail = str(body.get("detail") or body.get("message") or body)
    elif isinstance(body, str):
        detail = body
    else:
        detail = str(body)

    if response.status_code >= 500:
        raise IntelligentLayerServerError(
            f"Intelligent Layer returned HTTP {response.status_code}",
            status_code=response.status_code,
            body=body,
            detail=detail[:500],
        )
    raise IntelligentLayerClientError(
        f"Intelligent Layer returned HTTP {response.status_code}",
        status_code=response.status_code,
        body=body,
        detail=detail[:500],
    )


async def _request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
) -> Any:
    base = _base_url()
    if not base:
        raise IntelligentLayerUnreachableError(
            "INTELLIGENT_LAYER_BASE_URL is not configured",
            detail="Set INTELLIGENT_LAYER_BASE_URL to the Intelligent Layer base URL.",
        )
    url = f"{base}{path}"
    try:
        async with httpx.AsyncClient(timeout=_timeout()) as client:
            response = await client.request(
                method,
                url,
                params=params,
                json=json_body,
            )
    except httpx.HTTPError as exc:
        raise IntelligentLayerUnreachableError(
            "Intelligent Layer is unreachable",
            detail=f"{type(exc).__name__}: {exc}",
        ) from exc
    return _raise_for_status(response)


async def health() -> dict[str, Any]:
    return await _request("GET", "/api/v1/health")


async def version() -> dict[str, Any]:
    return await _request("GET", "/api/v1/version")


async def list_patterns(
    status: str | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """List pattern candidates.

    The upstream API accepts only a single status (or its default). When
    ``status`` is ``None`` ("all" in the UI), the three known statuses are
    fetched and merged so the proxy never invents rows. ``limit``/``offset``
    are applied after the merge because upstream does not paginate this list.
    """
    statuses: list[str | None]
    if status is None:
        statuses = ["pending", "verified", "rejected"]
    else:
        statuses = [status]

    items: list[dict[str, Any]] = []
    status_filter = status
    for one in statuses:
        params: dict[str, Any] = {}
        if one is not None:
            params["status"] = one
        payload = await _request("GET", "/api/v1/historical/patterns", params=params or None)
        if isinstance(payload, dict):
            batch = payload.get("items") or []
            if isinstance(batch, list):
                items.extend(batch)
            if status_filter is None and payload.get("status_filter") is not None:
                status_filter = payload.get("status_filter")

    # Stable order: confidence desc, then id, matching a human review list.
    def _sort_key(row: dict[str, Any]) -> tuple:
        score = row.get("confidence_score")
        try:
            score_val = float(score) if score is not None else -1.0
        except (TypeError, ValueError):
            score_val = -1.0
        return (-score_val, str(row.get("id") or ""))

    items_sorted = sorted(items, key=_sort_key)
    page = items_sorted[offset : offset + limit] if limit >= 0 else items_sorted[offset:]
    return {
        "status_filter": status if status is not None else "all",
        "count": len(page),
        "total": len(items_sorted),
        "limit": limit,
        "offset": offset,
        "items": page,
        "_via": "intelligent_layer",
    }


async def get_pattern(id: str) -> dict[str, Any]:
    return await _request("GET", f"/api/v1/historical/patterns/{id}")


async def update_pattern(id: str, status: str) -> dict[str, Any]:
    return await _request(
        "PATCH",
        f"/api/v1/historical/patterns/{id}",
        json_body={"status": status},
    )


async def list_cycles(limit: int) -> dict[str, Any]:
    return await _request(
        "GET",
        "/api/v1/agent/cycle-logs",
        params={"limit": limit},
    )


async def run_cycle() -> dict[str, Any]:
    return await _request("POST", "/api/v1/agent/run-cycle")


async def list_ingest_errors(
    run_id: str | None,
    since: str | None,
    limit: int,
) -> dict[str, Any]:
    params: dict[str, Any] = {"limit": limit}
    if run_id:
        params["run_id"] = run_id
    if since:
        params["since"] = since
    return await _request("GET", "/api/v1/historical/ingest-errors", params=params)
