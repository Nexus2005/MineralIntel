import type { ApiResult } from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function parseBody<T>(response: Response): Promise<T | null> {
  return (await response.json().catch(() => null)) as T | null;
}

function detailOf(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail) return detail;
  }
  return `HTTP ${status}`;
}

/**
 * GET a backend endpoint, returning a result wrapper rather than throwing.
 *
 * The backend deliberately answers 503 with a JSON body when the database is
 * unreachable, so the UI must be able to display that body instead of
 * showing a generic error.
 */
export async function apiGet<T>(path: string): Promise<ApiResult<T>> {
  const url = `${API_BASE_URL}${path}`;
  try {
    const response = await fetch(url, { cache: "no-store" });
    const body = await parseBody<T>(response);
    return {
      ok: response.ok,
      status: response.status,
      data: body,
      error: response.ok ? null : detailOf(body, response.status),
    };
  } catch (cause) {
    return {
      ok: false,
      status: 0,
      data: null,
      error:
        cause instanceof Error
          ? cause.message
          : "Request failed before receiving a response",
    };
  }
}

/** POST JSON to a backend endpoint with the same honest error wrapper. */
export async function apiPost<T>(
  path: string,
  payload: unknown,
): Promise<ApiResult<T>> {
  const url = `${API_BASE_URL}${path}`;
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const body = await parseBody<T>(response);
    return {
      ok: response.ok,
      status: response.status,
      data: body,
      error: response.ok ? null : detailOf(body, response.status),
    };
  } catch (cause) {
    return {
      ok: false,
      status: 0,
      data: null,
      error:
        cause instanceof Error
          ? cause.message
          : "Request failed before receiving a response",
    };
  }
}

/** PATCH JSON to a backend endpoint with the same honest error wrapper. */
export async function apiPatch<T>(
  path: string,
  payload: unknown,
): Promise<ApiResult<T>> {
  const url = `${API_BASE_URL}${path}`;
  try {
    const response = await fetch(url, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const body = await parseBody<T>(response);
    return {
      ok: response.ok,
      status: response.status,
      data: body,
      error: response.ok ? null : detailOf(body, response.status),
    };
  } catch (cause) {
    return {
      ok: false,
      status: 0,
      data: null,
      error:
        cause instanceof Error
          ? cause.message
          : "Request failed before receiving a response",
    };
  }
}

/** DELETE a backend endpoint; the response body is returned when there is one. */
export async function apiDelete<T>(path: string): Promise<ApiResult<T>> {
  const url = `${API_BASE_URL}${path}`;
  try {
    const response = await fetch(url, { method: "DELETE", cache: "no-store" });
    const body = await parseBody<T>(response);
    return {
      ok: response.ok,
      status: response.status,
      data: body,
      error: response.ok ? null : detailOf(body, response.status),
    };
  } catch (cause) {
    return {
      ok: false,
      status: 0,
      data: null,
      error:
        cause instanceof Error
          ? cause.message
          : "Request failed before receiving a response",
    };
  }
}

export const API_BASE = API_BASE_URL;

