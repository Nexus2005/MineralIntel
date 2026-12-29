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

export interface SourceStatusRow {
  key: string;
  label: string;
  document_type: string;
  requires_key: boolean;
  env_vars: string[];
  configured: boolean;
  detail: string;
  note: string;
}

export interface IngestionSourcesResponse {
  items: SourceStatusRow[];
  notes: string[];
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

/** Phase 5: canonical entities with how often the corpus mentions them. */
export interface EntityRow {
  id: string;
  entity_type: string;
  canonical_name: string;
  aliases: string[];
  mention_count: number;
}

export interface EntitiesResponse {
  total: number;
  limit: number;
  offset: number;
  items: EntityRow[];
}

/** One document↔entity link, carrying the verbatim evidence span. */
export interface EntityDocumentLink {
  document_id: string;
  title: string;
  publication_date: string | null;
  mention_type: string;
  extraction_method: string;
  confidence: number | null;
  evidence_text: string | null;
  evidence_location: string | null;
}

export interface EntityDocumentsResponse {
  total: number;
  limit: number;
  offset: number;
  items: EntityDocumentLink[];
}

/** Phase 8 — evidence graph. Every edge carries predicate + review status. */
export interface GraphEndpoint {
  id: string;
  canonical_name: string;
  entity_type: string;
}

export interface GraphRelationshipRow {
  id: string;
  subject: GraphEndpoint;
  predicate: string;
  object: GraphEndpoint;
  relationship_type: string;
  status: string;
  confidence: number | null;
  created_at: string;
}

export interface GraphEvidenceRow {
  id: string;
  document_id: string | null;
  evidence_text: string;
  evidence_location: string | null;
  extraction_method: string;
  review_status: string;
}

export interface GraphRelationshipDetail extends GraphRelationshipRow {
  evidence: GraphEvidenceRow[];
}

export interface GraphRelationshipsResponse {
  total: number;
  limit: number;
  offset: number;
  items: GraphRelationshipRow[];
}

export interface GraphNeighborhoodResponse {
  root: GraphEndpoint;
  nodes: GraphEndpoint[];
  edges: {
    id: string;
    subject_id: string;
    predicate: string;
    object_id: string;
    relationship_type: string;
    status: string;
    confidence: number | null;
  }[];
  depth: number;
  max_nodes: number;
}

/* ------------------------------------------------------------------ *
 * Phase 9 — analysis surfaces: dashboard, trends, catalog, gaps,
 * Intelligence Lab and Alerts. Types mirror the Pydantic schemas in
 * backend/app/schemas so a field rename breaks the build, not a screen.
 * ------------------------------------------------------------------ */

/** Present on every aggregate; `available: false` means "not measurable here". */
export interface Kpi {
  key: string;
  label: string;
  value: number;
  sublabel: string | null;
  href: string | null;
  available: boolean;
}

export interface CountItem {
  key: string;
  label: string;
  count: number;
}

export interface YearCount {
  year: number;
  count: number;
}

export interface NamedRef {
  id: string;
  name: string;
  entity_type: string | null;
}

export interface SourceRef {
  id: string;
  name: string;
  source_type: string;
}

/** A record row. Mirrors the search contract, so one card renders anywhere. */
export interface RecordCard {
  id: string;
  document_type: string;
  title: string;
  abstract: string | null;
  publication_date: string | null;
  source_url: string | null;
  doi: string | null;
  patent_number: string | null;
  processing_status: string;
  source: SourceRef;
}

/** A stated limitation, rendered verbatim so it cannot drift from the data. */
export interface CoverageNote {
  code: string;
  message: string;
  affected: number;
}

export interface JobCard {
  id: string;
  source_name: string | null;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  records_fetched: number;
  records_created: number;
  records_updated: number;
  records_unchanged: number;
  records_failed: number;
  created_at: string | null;
}

export interface SourceCoverageRow {
  name: string;
  source_type: string;
  document_count: number;
  last_ingested_at: string | null;
  last_job_status: string | null;
}

export interface OverviewResponse {
  generated_at: string;
  kpis: Kpi[];
  documents_total: number;
  records_by_type: CountItem[];
  records_by_year: YearCount[];
  records_missing_year: number;
  records_by_source: SourceCoverageRow[];
  entities_by_type: CountItem[];
  top_minerals: CountItem[];
  top_technologies: CountItem[];
  top_organisations: CountItem[];
  recent_records: RecordCard[];
  recent_jobs: JobCard[];
  review_queue: {
    pending_relationships: number;
    needs_review_links: number;
    documents_pending_processing: number;
  };
  relationships_by_status: Record<string, number>;
  coverage: CoverageNote[];
  notes: string[];
}

export interface FacetsResponse {
  document_types: CountItem[];
  sources: CountItem[];
  years: YearCount[];
  minerals: NamedRef[];
  technologies: NamedRef[];
  organisations: NamedRef[];
}

/**
 * Global Activity Map (GET /api/v1/map/countries).
 *
 * Geography is read from `documents.raw_metadata.authorships[].countries` — the
 * ISO-2 codes the upstream source recorded for author affiliations. It is
 * therefore NOT a statement about where minerals are: the response says how
 * many in-scope records carry no country at all, so the UI can state exactly
 * what an unlit country means.
 */
export interface MapCountryRow {
  country_code: string;
  document_count: number;
}

export interface MapCountriesResponse {
  total_documents: number;
  documents_with_country: number;
  countries: MapCountryRow[];
  filters: {
    mineral_id: string | null;
    technology_id: string | null;
    organisation_id: string | null;
    document_type: string | null;
    source: string | null;
    year_from: number | null;
    year_to: number | null;
  };
  notes: string[];
}

export interface CoverageSourceRow {
  id: string;
  name: string;
  source_type: string;
  base_url: string | null;
  is_active: boolean;
  last_ingested_at: string | null;
  document_count: number;
  documents_by_type: Record<string, number>;
  first_year: number | null;
  last_year: number | null;
  with_abstract: number;
  with_source_url: number;
  last_job_status: string | null;
  last_job_at: string | null;
  last_job_failure_count: number;
}

export interface CoverageResponse {
  sources: CoverageSourceRow[];
  documents_total: number;
  documents_with_abstract: number;
  documents_without_abstract: number;
  documents_with_source_url: number;
  documents_without_date: number;
  entities_total: number;
  entities_by_type: Record<string, number>;
  links_with_evidence: number;
  links_total: number;
  relationships_by_status: Record<string, number>;
  distinct_years: number;
  notes: CoverageNote[];
}

export interface AppliedFilters {
  mineral: string | null;
  mineral_id: string | null;
  technology: string | null;
  technology_id: string | null;
  organisation: string | null;
  organisation_id: string | null;
  document_type: string | null;
  source: string | null;
  year_from: number | null;
  year_to: number | null;
  group_by: string;
}

export interface TrendSeries {
  key: string;
  label: string;
  points: YearCount[];
  total: number;
  /** Points sum to this, which can be smaller than `total` (undated records). */
  dated_total: number;
}

export interface TrendsResponse {
  filters: AppliedFilters;
  range: { year_from: number | null; year_to: number | null };
  series: TrendSeries[];
  distribution: CountItem[];
  observed_year_totals: YearCount[];
  total_records: number;
  total_without_year: number;
  notes: string[];
}

export interface CatalogRow {
  id: string;
  entity_type: string;
  name: string;
  aliases: string[];
  record_count: number;
  mention_count: number;
  record_types: Record<string, number>;
  first_year: number | null;
  last_year: number | null;
  metadata: Record<string, unknown>;
}

export interface CatalogPage {
  total: number;
  limit: number;
  offset: number;
  items: CatalogRow[];
  filters: Record<string, string>;
  applied_entity_type: string | null;
}

export interface EvidenceSpan {
  document_id: string;
  title: string;
  publication_date: string | null;
  mention_type: string;
  extraction_method: string;
  confidence: number | null;
  review_status: string;
  evidence_text: string | null;
  evidence_location: string | null;
  excerpt: string | null;
  evidence_url: string | null;
}

export interface CatalogDetail {
  id: string;
  entity_type: string;
  name: string;
  normalized_name: string;
  aliases: string[];
  metadata: Record<string, unknown>;
  counts: {
    documents_total: number;
    documents_by_type: Record<string, number>;
    technologies: number;
    organisations: number;
    minerals: number;
    relationships: number;
  };
  first_year: number | null;
  last_year: number | null;
  activity_by_year: { year: number; documents: number }[];
  records: RecordCard[];
  records_by_type: Record<string, RecordCard[]>;
  related_technologies: NamedRef[];
  related_organisations: NamedRef[];
  related_minerals: NamedRef[];
  co_occurring: NamedRef[];
  evidence: EvidenceSpan[];
  relationships: Record<string, unknown>[];
  coverage: CoverageNote[];
}

export interface SharedFeature {
  kind: string;
  value: string;
  detail: string | null;
}

/** A *candidate* pair. The score is a similarity signal, not proof. */
export interface OverlapPair {
  id: string;
  record_a: RecordCard;
  record_b: RecordCard;
  shared_features: SharedFeature[];
  method: string;
  score: number;
  token_similarity: number | null;
  entity_overlap: number;
  evidence_excerpt: string | null;
  label: string;
  review_status: string;
  cross_source: boolean;
}

export interface GapCandidate {
  id: string;
  mineral_id: string | null;
  mineral_name: string | null;
  technology_id: string | null;
  technology_name: string | null;
  record_count: number;
  mineral_record_count: number;
  technology_record_count: number;
  coverage_ratio: number;
  opportunity_score: number;
  rationale: string;
  statement: string;
  review_status: string;
  records: RecordCard[];
}

export interface HeatmapCell {
  row: string;
  column: string;
  value: number;
  row_total: number;
  column_total: number;
  sparse: boolean;
}

export interface HeatmapResponse {
  row_label: string;
  column_label: string;
  rows: string[];
  columns: string[];
  cells: HeatmapCell[];
  max_value: number;
  scale: { label: string; detail: string }[];
}

export interface Insight {
  key: string;
  title: string;
  detail: string;
  basis: string;
}

export interface GapOverviewResponse {
  generated_at: string;
  kpis: Kpi[];
  heatmap: HeatmapResponse;
  top_gaps: GapCandidate[];
  top_overlaps: OverlapPair[];
  insights: Insight[];
  overlap_methods: string[];
  sparse_threshold: number;
  total_records: number;
  entities_considered: number;
  coverage: CoverageNote[];
  notes: string[];
}

export interface GapListResponse {
  total: number;
  limit: number;
  offset: number;
  sparse_threshold: number;
  items: GapCandidate[];
  notes: string[];
}

export interface OverlapListResponse {
  total: number;
  limit: number;
  offset: number;
  method: string;
  min_score: number;
  items: OverlapPair[];
  notes: string[];
}



/* ------------------------------- Intelligence Lab ------------------------------- */

export interface ResearchFilters {
  mineral_id: string | null;
  technology_id: string | null;
  organisation_id: string | null;
  document_type: string | null;
  source: string | null;
  year_from: number | null;
  year_to: number | null;
}

export interface ResearchSection {
  key: string;
  heading: string;
  body: string;
  /** True when a model wrote the prose; measured blocks are always false. */
  generated: boolean;
  grounded_in: string | null;
}

export interface ResearchSessionRow {
  id: string;
  question: string;
  status: "completed" | "insufficient_evidence" | "ai_unavailable" | "failed";
  created_at: string;
  evidence_count: number;
  model: string | null;
  latency_ms: number | null;
  analysis_mode: string;
  filters: AppliedFilters | Record<string, unknown>;
}

export interface ResearchSession extends ResearchSessionRow {
  summary: string | null;
  sections: ResearchSection[];
  records: RecordCard[];
  evidence: EvidenceSpan[];
  gaps: Record<string, unknown>[];
  messages: string[];
  coverage: string[];
  ai_used: boolean;
  /** Always false: a session runs inside the request that asked for it. */
  scheduling_active: boolean;
  report_available: boolean;
}

export interface ResearchSessionPage {
  total: number;
  limit: number;
  offset: number;
  items: ResearchSessionRow[];
}

export interface ResearchRequest {
  question: string;
  filters?: Partial<ResearchFilters>;
  analysis_mode?: "evidence_review" | "technology_landscape" | "gap_scan";
  max_records?: number;
  use_ai?: boolean;
}

/* ------------------------------------ Alerts ------------------------------------ */

export interface AlertMatch {
  record: RecordCard;
  matched_term: string | null;
  reason: string;
}

export interface AlertRow {
  id: string;
  name: string;
  alert_type: string;
  query: string | null;
  entity_id: string | null;
  entity_name: string | null;
  document_types: string[];
  frequency: string;
  enabled: boolean;
  created_at: string;
  /** Set only when a request actually evaluated this alert. */
  last_checked_at: string | null;
  match_count: number;
  new_since_last_check: number;
  preview: AlertMatch[];
  /** Always false: this platform runs no scheduler. */
  scheduling_active: boolean;
  note: string | null;
  notes?: string[];
}

export interface AlertsResponse {
  total: number;
  items: AlertRow[];
  scheduling_active: boolean;
  notes: string[];
}

export interface AlertCreateRequest {
  name: string;
  alert_type?: "query" | "mineral" | "technology" | "organisation";
  query?: string | null;
  entity_id?: string | null;
  document_types?: string[];
  frequency?: "manual" | "daily" | "weekly";
  enabled?: boolean;
}

export interface AlertDeleteResponse {
  deleted: boolean;
  id: string;
}
