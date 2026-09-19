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

export interface SearchItem {
  id: string;
  document_type: string;
  title: string;
  abstract: string | null;
  publication_date: string | null;
  source_url: string | null;
  doi: string | null;
  patent_number: string | null;
  processing_status: string;
  source: { id: string; name: string; source_type: string };
}

export interface SearchResponse {
  total: number;
  limit: number;
  offset: number;
  query: string | null;
  items: SearchItem[];
}

export interface DocumentDetail extends SearchItem {
  raw_metadata: Record<string, unknown> | null;
}

export interface MetricsResponse {
  documents_total: number;
  sources_active: number;
  jobs_total: number;
  documents_by_type: Record<string, number>;
  documents_by_year: Record<string, number>;
  documents_missing_year: number;
}

export interface LastJob {
  id: string;
  status: string;
  records_fetched: number | null;
  records_created: number | null;
  records_failed: number | null;
  created_at: string;
}

export interface SourceRow {
  id: string;
  name: string;
  source_type: string;
  base_url: string | null;
  is_active: boolean;
  last_ingested_at: string | null;
  document_count: number;
  last_job: LastJob | null;
}

export interface SourcesResponse {
  items: SourceRow[];
}

export interface IngestionJobRow {
  id: string;
  source_name: string | null;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  records_fetched: number | null;
  records_created: number | null;
  records_updated: number | null;
  records_unchanged: number | null;
  records_failed: number | null;
  error_log: unknown;
  created_at: string | null;
}

export interface JobsResponse {
  items: IngestionJobRow[];
}

export interface RunResponse {
  status: string;
  idempotency_key: string;
  message: string;
}

export interface AssistantEvidence {
  document_id: string;
  title: string;
  source_url: string | null;
  snippet: string;
  publication_date: string | null;
  source_name: string;
}

export interface AssistantResponse {
  status: "answered" | "insufficient_evidence" | "ai_unavailable" | "error";
  answer: string | null;
  message: string | null;
  citations: { document_id: string; title?: string }[];
  evidence: AssistantEvidence[];
  model: string | null;
  latency_ms: number | null;
}
