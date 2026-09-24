"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ErrorBox, Loading, PageHeader, Section, type Loadable } from "@/components/common";
import { apiGet } from "@/lib/api-client";

/**
 * Result page for one agent run: documents table, DB groupings, and the
 * mandatory "What this result does NOT show" notice. No PDF export, no synthesis.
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

export const NO_SYNTHESIS_NOTICE =
  "What this result does NOT show: This page presents only retrieved document metadata and database grouping counts. It does not contain synthesized findings, narrative conclusions, recommendations, trend charts, forecasts, or any LLM-generated analysis. Those capabilities belong to later phases.";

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

export default function AgentRunResultPage() {
  const params = useParams<{ id: string }>();
  const runId = params?.id ?? "";
  const router = useRouter();
  const [detail, setDetail] = useState<Loadable<RunDetail> | null>(null);
  const [grouping, setGrouping] = useState<Loadable<GroupingBody> | null>(null);
  const [page, setPage] = useState(0);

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
  }, [runId]);

  useEffect(() => {
    void load();
  }, [load]);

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
          lead="Retrieved documents and database groupings for one query. No synthesis on this page."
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
                <tr key={doc.id} className="border-b last:border-0 align-top">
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
        title="Section 2 · Grouping"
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

      <Section title="Section 3 · Scope limits" hint="Mandatory, verbatim">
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
