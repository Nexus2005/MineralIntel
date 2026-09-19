import type { ApiResult } from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/**
 * GET a backend endpoint, returning a result wrapper rather than throwing.
 *
 * The backend deliberately answers 503 with a JSON body when the database is
 * unreachable, so the dashboard must be able to display that body instead of
 * showing a generic error.
 */
export async function apiGet<T>(path: string): Promise<ApiResult<T>> {
  const url = `${API_BASE_URL}${path}`;
  try {
    const response = await fetch(url, { cache: "no-store" });
    const body = (await response.json().catch(() => null)) as T | null;
    return {
      ok: response.ok,
      status: response.status,
      data: body,
      error: response.ok
        ? null
        : (body as { detail?: string } | null)?.detail ??
          `HTTP ${response.status}`,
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
