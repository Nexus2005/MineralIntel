"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { ErrorBox, Loading, PageHeader, Section, type Loadable } from "@/components/common";
import { apiGet, apiPost } from "@/lib/api-client";

/**
 * Result page for one agent run: documents table, Phase 3 synthesis, DB
 * groupings, and the mandatory "What this result does NOT show" notice.
 * No PDF export. Synthesis is grounded only in retrieved documents.
 */

type RunDocument = {
  id: string;
  title: string;
  document_type: string;
  source: string | null;
  publication_date: string | null;
  source_url: string | null;
};

type RunDetail = {
  run_id: string;
  query: string;
  sources: string[];
  depth: string | null;
  time_range: string | null;
  max_documents: number | null;
  include_visualizations: boolean;
  created_at: string | null;
  status: string;
  document_count: number;
  documents: RunDocument[];
  filters_applied: Record<string, unknown>;
  _via?: string;
};

type NamedCount = { name: string; document_count: number };

type GroupingBody = {
  by_document_type: Record<string, number>;
  by_year: Record<string, number>;
  by_source: Record<string, number>;
  by_mineral: NamedCount[];
  by_technologies: NamedCount[];
  document_count: number;
  grouping_method: string;
  query?: string;
  run_id?: string;
  created_at?: string | null;
  _via?: string;
};

type Finding = { claim: string; citations: string[] };
type Technique = { name: string; summary: string; citations: string[] };
type Institution = { name: string; kind: string; citations: string[] };

type SynthesisSections = {
  executive_summary: string;
  key_findings: Finding[];
  techniques_identified: Technique[];
  institutions_and_sources: Institution[];
  limitations: string;
  insufficient_evidence: boolean;
  key_findings_insufficient_evidence?: boolean;
  techniques_identified_insufficient_evidence?: boolean;
  institutions_and_sources_insufficient_evidence?: boolean;
};

type SynthesisBody = {
  status: string;
  model: string | null;
  message?: string;
  raw?: string;
  sections: SynthesisSections | null;
  citation_validation?: { kept: number; dropped: string[] };
  generated_at?: string;
  _via?: string;
};

export const NO_SYNTHESIS_NOTICE =
  "What this result does NOT show: This page presents retrieved document metadata, database grouping counts, and synthesis generated from the retrieved documents only. It does not contain cross-source correlation narratives, generated diagrams, forecasts, or PDF/DOCX export. Those capabilities belong to later phases.";

const PAGE_SIZE = 20;

function failMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const err = (body as { error?: { message?: string; detail?: string } }).error;
    if (err?.detail) return err.detail;
    if (err?.message) return err.message;
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail) return detail;
  }
  return fallback;
}

function CountTable({
  title,
  rows,
  testId,
  emptyLabel,
}: {
  title: string;
  rows: { label: string; count: number }[];
  testId: string;
  emptyLabel: string;
}) {
  return (
    <div data-testid={testId}>
      <h3 className="section-label mb-2">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-[12.5px] muted">{emptyLabel}</p>
      ) : (
        <table className="w-full text-left text-[13px]">
          <thead>
            <tr className="border-b text-[11px] uppercase tracking-wide muted">
              <th className="py-1.5 pr-3">Key</th>
              <th className="py-1.5 text-right">Documents</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label} className="border-b last:border-0">
                <td className="py-1.5 pr-3">{row.label}</td>
                <td className="py-1.5 text-right tabular-nums">{row.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function dictRows(dict: Record<string, number> | undefined): { label: string; count: number }[] {
  if (!dict) return [];
  return Object.entries(dict)
    .map(([label, count]) => ({ label, count: Number(count) || 0 }))
    .sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
}

const DOC_ID_PATTERN = /\[doc:([0-9a-fA-F-]{36})\]/g;

function InlineCitations({
  text,
  onCite,
}: {
  text: string;
  onCite: (id: string) => void;
}) {
  const parts: ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  DOC_ID_PATTERN.lastIndex = 0;
  while ((match = DOC_ID_PATTERN.exec(text)) !== null) {
    if (match.index > last) {
      parts.push(text.slice(last, match.index));
    }
    const id = match[1];
    parts.push(
      <button
        key={`${match.index}-${id}`}
        type="button"
        className="mx-0.5 inline-flex items-center rounded-full border border-[var(--accent)] bg-[var(--accent-soft)] px-1.5 py-0 align-baseline text-[10px] font-semibold text-[var(--accent)]"
        data-testid={`citation-chip-${id}`}
        data-cite-id={id}
        onClick={() => onCite(id)}
        title={`Scroll to document ${id.slice(0, 8)}…`}
      >
        doc:{id.slice(0, 8)}
      </button>,
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) {
    parts.push(text.slice(last));
  }
  return <>{parts}</>;
}

function InsufficientLabel({ testId }: { testId: string }) {
  return (
    <p
      className="text-[12.5px] font-medium text-[var(--amber)]"
      data-testid={testId}
    >
      Insufficient evidence in the retrieved set
    </p>
  );
}

export default function AgentRunResultPage() {
  const params = useParams<{ id: string }>();
  const runId = params?.id ?? "";
  const router = useRouter();
  const [detail, setDetail] = useState<Loadable<RunDetail> | null>(null);
  const [grouping, setGrouping] = useState<Loadable<GroupingBody> | null>(null);
  const [page, setPage] = useState(0);
  const [synthesis, setSynthesis] = useState<SynthesisBody | null>(null);
  const [synthesisMissing, setSynthesisMissing] = useState(false);
  const [synthesisLoading, setSynthesisLoading] = useState(false);
  const [synthesisError, setSynthesisError] = useState<string | null>(null);

  const loadSynthesis = useCallback(async () => {
    if (!runId) return;
    const result = await apiGet<{ synthesis: SynthesisBody } | SynthesisBody>(
      `/api/v1/agent/runs/${encodeURIComponent(runId)}/synthesis`,
    );
    if (result.ok && result.data) {
      const body = "synthesis" in result.data ? result.data.synthesis : (result.data as SynthesisBody);
      setSynthesis(body);
      setSynthesisMissing(false);
      setSynthesisError(null);
    } else if (result.status === 404) {
      setSynthesis(null);
      setSynthesisMissing(true);
      setSynthesisError(null);
    } else {
      setSynthesis(null);
      setSynthesisMissing(false);
      setSynthesisError(result.error ?? "Could not load synthesis");
    }
  }, [runId]);

  const load = useCallback(async () => {
    if (!runId) return;
    setDetail({ state: "loading" });
    setGrouping({ state: "loading" });
    const [detailResult, groupingResult] = await Promise.all([
      apiGet<RunDetail>(`/api/v1/agent/runs/${encodeURIComponent(runId)}`),
      apiGet<GroupingBody>(`/api/v1/agent/runs/${encodeURIComponent(runId)}/grouping`),
    ]);
    if (detailResult.ok && detailResult.data) {
      setDetail({ state: "loaded", value: detailResult.data });
    } else {
      setDetail({
        state: "error",
        message: failMessage(detailResult.data, detailResult.error ?? "Run not found"),
      });
    }
    if (groupingResult.ok && groupingResult.data) {
      setGrouping({ state: "loaded", value: groupingResult.data });
    } else {
      setGrouping({
        state: "error",
        message: failMessage(groupingResult.data, groupingResult.error ?? "Grouping failed"),
      });
    }
    await loadSynthesis();
  }, [runId, loadSynthesis]);

  useEffect(() => {
    void load();
  }, [load]);

  const generateSynthesis = useCallback(async () => {
    if (!runId || synthesisLoading) return;
    setSynthesisLoading(true);
    setSynthesisError(null);
    const result = await apiPost<SynthesisBody>(
      `/api/v1/agent/runs/${encodeURIComponent(runId)}/synthesize`,
      {},
    );
    setSynthesisLoading(false);
    if (result.ok && result.data) {
      setSynthesis(result.data);
      setSynthesisMissing(false);
    } else {
      setSynthesisError(
        failMessage(result.data, result.error ?? "Synthesis request failed"),
      );
    }
  }, [runId, synthesisLoading]);

  const scrollToDocument = useCallback(
    (docId: string) => {
      const docs = detail?.state === "loaded" ? detail.value.documents : [];
      const index = docs.findIndex((d) => d.id === docId);
      if (index >= 0) {
        const targetPage = Math.floor(index / PAGE_SIZE);
        setPage(targetPage);
      }
      window.requestAnimationFrame(() => {
        const el = document.getElementById(`doc-${docId}`);
        if (el && typeof el.scrollIntoView === "function") {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      });
    },
    [detail],
  );

  const exportJson = useCallback(async () => {
    const response = await apiGet<Record<string, unknown>>(
      `/api/v1/agent/runs/${encodeURIComponent(runId)}/export`,
    );
    if (!response.ok || !response.data) {
      return;
    }
    const blob = new Blob([JSON.stringify(response.data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `agent-run-${runId}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  }, [runId]);

  const documents = detail?.state === "loaded" ? detail.value.documents : [];
  const pageCount = Math.max(1, Math.ceil(documents.length / PAGE_SIZE));
  const pageDocs = useMemo(
    () => documents.slice(page * PAGE_SIZE, page * PAGE_SIZE + PAGE_SIZE),
    [documents, page],
  );

  const groupValue = grouping?.state === "loaded" ? grouping.value : null;
  const mineralRows = (groupValue?.by_mineral ?? []).map((row) => ({
    label: row.name,
    count: row.document_count,
  }));
  const techRows = (groupValue?.by_technologies ?? []).map((row) => ({
    label: row.name,
    count: row.document_count,
  }));

  if (detail === null || detail.state === "loading") {
    return (
      <div className="flex flex-col gap-5">
        <PageHeader
          eyebrow="Agent / Result"
          title="Agent run result"
          lead="Retrieved documents, grounded synthesis, and database groupings for one query."
          actions={
            <Link href="/agent" className="btn-secondary text-[13px]">
              Back to wizard
            </Link>
          }
        />
        <Loading label="Loading run…" />
      </div>
    );
  }

  if (detail.state === "error") {
    return (
      <div className="flex flex-col gap-5">
        <PageHeader
          eyebrow="Agent / Result"
          title="Agent run result"
          lead="Retrieved documents and database groupings for one query."
          actions={
            <Link href="/agent" className="btn-secondary text-[13px]">
              Back to wizard
            </Link>
          }
        />
        <ErrorBox message={detail.message} />
      </div>
    );
  }

  const run = detail.value;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent / Result"
        title={run.query}
        lead={`Run ${run.run_id.slice(0, 8)}… · ${run.document_count} documents · created ${
          run.created_at ?? "—"
        }`}
        actions={
          <>
            <button
              type="button"
              className="btn-secondary text-[13px]"
              onClick={() => {
                try {
                  sessionStorage.setItem("agent-rerun-query", run.query);
                } catch {
                  /* ignore */
                }
                router.push("/agent");
              }}
              data-testid="rerun-button"
            >
              Re-run this query
            </button>
            <button
              type="button"
              className="btn-secondary text-[13px]"
              onClick={() => void exportJson()}
              data-testid="export-json"
            >
              Export raw result (JSON)
            </button>
            <Link href="/agent" className="btn-ghost text-[13px]">
              Back to wizard
            </Link>
          </>
        }
      />

      <Section title="Run metadata" hint={`_via: ${run._via ?? "main_platform"}`}>
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" data-testid="run-metadata">
          <div className="card-soft p-3">
            <dt className="text-[11px] font-semibold muted">Status</dt>
            <dd className="mt-0.5 text-sm font-bold">{run.status}</dd>
          </div>
          <div className="card-soft p-3">
            <dt className="text-[11px] font-semibold muted">Depth</dt>
            <dd className="mt-0.5 text-sm font-bold">{run.depth ?? "—"}</dd>
          </div>
          <div className="card-soft p-3">
            <dt className="text-[11px] font-semibold muted">Time range</dt>
            <dd className="mt-0.5 text-sm font-bold">{run.time_range ?? "—"}</dd>
          </div>
          <div className="card-soft p-3">
            <dt className="text-[11px] font-semibold muted">Sources</dt>
            <dd className="mt-0.5 text-sm font-bold">{run.sources.join(", ") || "—"}</dd>
          </div>
        </dl>
      </Section>

      <Section
        title="Section 1 · Retrieved documents"
        hint={`${documents.length} shown · page ${page + 1} of ${pageCount}`}
      >
        <div data-testid="documents-table" className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="border-b text-[11px] uppercase tracking-wide muted">
                <th className="py-2 pr-3">Title</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2">Date</th>
              </tr>
            </thead>
            <tbody>
              {pageDocs.map((doc) => (
                <tr
                  key={doc.id}
                  id={`doc-${doc.id}`}
                  data-testid={`doc-row-${doc.id}`}
                  className="border-b last:border-0 align-top"
                >
                  <td className="py-2 pr-3">
                    {doc.source_url ? (
                      <a href={doc.source_url} target="_blank" rel="noreferrer" className="font-medium">
                        {doc.title}
                      </a>
                    ) : (
                      doc.title
                    )}
                  </td>
                  <td className="py-2 pr-3">
                    <span className="pill pill-blue">{doc.document_type}</span>
                  </td>
                  <td className="py-2 pr-3">{doc.source ?? "—"}</td>
                  <td className="py-2 whitespace-nowrap">{doc.publication_date ?? "—"}</td>
                </tr>
              ))}
              {pageDocs.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-3 muted" data-testid="documents-empty">
                    No documents matched this query under the applied filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {pageCount > 1 && (
          <div className="mt-3 flex items-center gap-2">
            <button
              type="button"
              className="btn-ghost text-[12px]"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              Previous
            </button>
            <span className="text-[12px] muted2">
              Page {page + 1} / {pageCount}
            </span>
            <button
              type="button"
              className="btn-ghost text-[12px]"
              disabled={page >= pageCount - 1}
              onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
            >
              Next
            </button>
          </div>
        )}
      </Section>

      <Section
        title="Section 2 · Synthesis"
        hint={
          synthesis?.model
            ? `${synthesis.status} · ${synthesis.model}`
            : synthesis
              ? synthesis.status
              : synthesisMissing
                ? "Not generated yet"
                : undefined
        }
      >
        <div data-testid="synthesis-section">
          {synthesisLoading ? (
            <div className="flex items-center gap-2" data-testid="synthesis-loading">
              <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-[var(--accent)] border-t-transparent" />
              <span className="text-[13px] muted2">Generating synthesis...</span>
            </div>
          ) : synthesisError ? (
            <ErrorBox message={synthesisError} />
          ) : synthesis ? (
            <SynthesisBodyView synthesis={synthesis} onCite={scrollToDocument} />
          ) : synthesisMissing ? (
            <div className="flex flex-col items-start gap-2">
              <p className="text-[13px] muted2">
                No synthesis has been generated for this run yet.
              </p>
              <button
                type="button"
                className="btn-primary text-[13px]"
                onClick={() => void generateSynthesis()}
                data-testid="generate-synthesis"
              >
                Generate synthesis
              </button>
            </div>
          ) : (
            <Loading label="Loading synthesis…" />
          )}
        </div>
      </Section>

      <Section
        title="Section 3 · Grouping"
        hint={groupValue ? `${groupValue.grouping_method} · ${groupValue.document_count} docs` : undefined}
      >
        {grouping === null || grouping.state === "loading" ? (
          <Loading label="Loading groupings…" />
        ) : grouping.state === "error" ? (
          <ErrorBox message={grouping.message} />
        ) : (
          <div className="grid gap-5 lg:grid-cols-2" data-testid="grouping-section">
            <CountTable
              title="By document type"
              testId="group-by-type"
              rows={dictRows(groupValue?.by_document_type)}
              emptyLabel="No documents in this run."
            />
            <CountTable
              title="By year"
              testId="group-by-year"
              rows={dictRows(groupValue?.by_year)}
              emptyLabel="No dated documents in this run."
            />
            <CountTable
              title="By source"
              testId="group-by-source"
              rows={dictRows(groupValue?.by_source)}
              emptyLabel="No sources in this run."
            />
            <CountTable
              title="By mineral"
              testId="group-by-mineral"
              rows={mineralRows}
              emptyLabel="No mineral entity links for this run."
            />
            <CountTable
              title="By technology"
              testId="group-by-technology"
              rows={techRows}
              emptyLabel="No technology entity links for this run."
            />
          </div>
        )}
      </Section>

      <Section title="Section 4 · Scope limits" hint="Mandatory, verbatim">
        <p
          className="card-soft border-[var(--amber)] bg-[var(--accent-soft)] p-4 text-[13px] leading-relaxed"
          data-testid="no-synthesis-notice"
        >
          {NO_SYNTHESIS_NOTICE}
        </p>
      </Section>
    </div>
  );
}

function SynthesisBodyView({
  synthesis,
  onCite,
}: {
  synthesis: SynthesisBody;
  onCite: (id: string) => void;
}) {
  if (synthesis.status === "provider_unavailable") {
    return (
      <div className="card-soft border-[var(--red)] bg-[var(--red-soft)] p-4" data-testid="synthesis-provider-unavailable">
        <p className="text-[13px] font-semibold" style={{ color: "var(--red)" }}>
          Provider unavailable
        </p>
        <p className="mt-1 text-[12.5px] leading-relaxed">
          {synthesis.message ?? "The LLM provider could not be reached."}
        </p>
        <p className="mt-2 text-[12px] muted2">
          The run itself is valid; only synthesis failed. No synthesis text was fabricated.
        </p>
      </div>
    );
  }

  if (synthesis.status === "unparsable_model_output") {
    return (
      <div className="card-soft border-[var(--amber)] bg-[var(--accent-soft)] p-4" data-testid="synthesis-unparsable">
        <p className="text-[13px] font-semibold text-[var(--amber)]">
          Model output was not valid JSON
        </p>
        <p className="mt-1 text-[12.5px] muted2">
          {synthesis.message ?? "The model reply could not be parsed after one retry."}
        </p>
        <details className="mt-2">
          <summary className="cursor-pointer text-[12px] font-medium">Raw model text</summary>
          <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded border border-[var(--line)] bg-[var(--bg)] p-2 text-[11px]">
            {synthesis.raw ?? ""}
          </pre>
        </details>
      </div>
    );
  }

  const sections = synthesis.sections;
  if (!sections) {
    return <p className="text-[13px] muted2" data-testid="synthesis-empty">No synthesis sections.</p>;
  }

  if (sections.insufficient_evidence && !sections.executive_summary && !sections.key_findings.length) {
    return (
      <div data-testid="synthesis-insufficient">
        <p className="text-[13px] font-medium text-[var(--amber)]">
          Insufficient evidence in the retrieved set
        </p>
        <p className="mt-1 text-[12.5px] muted2">{sections.limitations}</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5" data-testid="synthesis-content">
      <div>
        <h3 className="section-label mb-2" data-testid="synthesis-executive-summary-label">
          Executive Summary
        </h3>
        <p className="text-[13.5px] leading-relaxed" data-testid="synthesis-executive-summary">
          <InlineCitations text={sections.executive_summary} onCite={onCite} />
        </p>
      </div>

      <div>
        <h3 className="section-label mb-2" data-testid="synthesis-key-findings-label">
          Key Findings
        </h3>
        {sections.key_findings_insufficient_evidence ? (
          <InsufficientLabel testId="synthesis-key-findings-insufficient" />
        ) : sections.key_findings.length === 0 ? (
          <p className="text-[12.5px] muted">No findings with valid citations.</p>
        ) : (
          <ul className="flex flex-col gap-2" data-testid="synthesis-key-findings">
            {sections.key_findings.map((finding, index) => (
              <li key={index} className="text-[13.5px] leading-relaxed">
                <InlineCitations text={finding.claim} onCite={onCite} />
                <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">
                  {finding.citations.map((cid) => (
                    <button
                      key={cid}
                      type="button"
                      className="rounded-full border border-[var(--accent)] bg-[var(--accent-soft)] px-1.5 py-0 text-[10px] font-semibold text-[var(--accent)]"
                      data-testid={`citation-chip-${cid}`}
                      data-cite-id={cid}
                      onClick={() => onCite(cid)}
                    >
                      doc:{cid.slice(0, 8)}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3 className="section-label mb-2" data-testid="synthesis-techniques-label">
          Techniques Identified
        </h3>
        {sections.techniques_identified_insufficient_evidence ? (
          <InsufficientLabel testId="synthesis-techniques-insufficient" />
        ) : sections.techniques_identified.length === 0 ? (
          <p className="text-[12.5px] muted">No techniques with valid citations.</p>
        ) : (
          <ul className="flex flex-col gap-3" data-testid="synthesis-techniques">
            {sections.techniques_identified.map((tech, index) => (
              <li key={index} className="text-[13.5px] leading-relaxed">
                <span className="font-semibold">{tech.name}</span>
                {tech.summary ? <span className="muted2"> — {tech.summary}</span> : null}
                <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">
                  {tech.citations.map((cid) => (
                    <button
                      key={cid}
                      type="button"
                      className="rounded-full border border-[var(--accent)] bg-[var(--accent-soft)] px-1.5 py-0 text-[10px] font-semibold text-[var(--accent)]"
                      data-testid={`citation-chip-${cid}`}
                      data-cite-id={cid}
                      onClick={() => onCite(cid)}
                    >
                      doc:{cid.slice(0, 8)}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3 className="section-label mb-2" data-testid="synthesis-institutions-label">
          Institutions and Sources
        </h3>
        {sections.institutions_and_sources_insufficient_evidence ? (
          <InsufficientLabel testId="synthesis-institutions-insufficient" />
        ) : sections.institutions_and_sources.length === 0 ? (
          <p className="text-[12.5px] muted">No institutions or sources with valid citations.</p>
        ) : (
          <ul className="flex flex-col gap-2" data-testid="synthesis-institutions">
            {sections.institutions_and_sources.map((item, index) => (
              <li key={index} className="text-[13.5px] leading-relaxed">
                <span className="font-medium">{item.name}</span>
                <span className="pill pill-blue ml-2 text-[10px]">{item.kind}</span>
                <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">
                  {item.citations.map((cid) => (
                    <button
                      key={cid}
                      type="button"
                      className="rounded-full border border-[var(--accent)] bg-[var(--accent-soft)] px-1.5 py-0 text-[10px] font-semibold text-[var(--accent)]"
                      data-testid={`citation-chip-${cid}`}
                      data-cite-id={cid}
                      onClick={() => onCite(cid)}
                    >
                      doc:{cid.slice(0, 8)}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3 className="section-label mb-2" data-testid="synthesis-limitations-label">
          Limitations
        </h3>
        <p className="text-[13.5px] leading-relaxed" data-testid="synthesis-limitations">
          <InlineCitations text={sections.limitations} onCite={onCite} />
        </p>
      </div>

      {synthesis.citation_validation ? (
        <p className="text-[11.5px] muted2" data-testid="citation-validation">
          Citations kept: {synthesis.citation_validation.kept}
          {synthesis.citation_validation.dropped.length > 0
            ? ` · dropped: ${synthesis.citation_validation.dropped.length}`
            : ""}
        </p>
      ) : null}
    </div>
  );
}
