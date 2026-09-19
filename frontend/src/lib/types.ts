/** Shared API response types, mirroring the backend Pydantic schemas. */

export interface HealthResponse {
  status: string;
  env?: string;
}

export interface DbHealthResponse {
  status: string;
  database?: string;
  server_version?: string;
  /** Present only when the database is unreachable (HTTP 503). */
  error_type?: string;
  detail?: string;
}

/** Result wrapper so a 503 can be rendered instead of thrown. */
export interface ApiResult<T> {
  ok: boolean;
  status: number;
  data: T | null;
  error: string | null;
}
