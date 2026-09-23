"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ErrorBox, Loading, PageHeader, Section, type Loadable } from "@/components/common";
import { apiGet, apiPatch } from "@/lib/api-client";

/**
 * One pattern candidate: evidence, confidence breakdown, verify/reject.
 * Patch goes through the main-platform proxy; the Intelligent Layer owns the row.
 */

type Evidence = {
  kind?: string;
  id?: string;
  source?: string;
  title?: string;
  place_name?: string;
  evidence_text?: string;
  url?: string;
  document_id?: string;
};

type Breakdown = {
  source_reliability?: number;
  extraction_confidence?: number;
  cross_source_agreement?: number;
  n_sources?: number;
  weights?: Record<string, number>;
};

type PatternDetail = {
  id: string;
  mineral_name?: string | null;
  mineral_name_raw?: string | null;
  place_name?: string | null;
  confidence_score?: number | null;
  status: string;
  source_count: number;
  correlation_method?: string;
  confidence_breakdown?: Breakdown | null;
  supporting_documents?: Evidence[];
  contradicting_documents?: Evidence[];
  error?: { message?: string; detail?: string };
  _via?: string;
};

function failMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const err = (body as { error?: { message?: string; detail?: string } }).error;
    if (err?.detail) return err.detail;
    if (err?.message) return err.message;
  }
  return fallback;
}

function BreakdownTable({ breakdown }: { breakdown: Breakdown }) {
  const rows: { key: string; label: string; value: number | undefined }[] = [
    { key: "source_reliability", label: "Source reliability", value: breakdown.source_reliability },
    {
      key: "extraction_confidence",
      label: "Extraction confidence",
      value: breakdown.extraction_confidence,
    },
    {
      key: "cross_source_agreement",
      label: "Cross-source agreement",
      value: breakdown.cross_source_agreement,
    },
  ];
  return (
    <div data-testid="confidence-breakdown">
      <table className="w-full text-left text-[13px]">
        <thead>
          <tr className="border-b text-[11px] uppercase tracking-wide muted">
            <th className="py-2 pr-3">Component</th>
            <th className="py-2 pr-3">Value</th>
            <th className="py-2">Weight</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className="border-b last:border-0">
              <td className="py-2 pr-3 font-medium">{row.label}</td>
              <td className="py-2 pr-3 tabular-nums">
                {typeof row.value === "number" ? row.value : "—"}
              </td>
              <td className="py-2 tabular-nums">
                {breakdown.weights?.[row.key] !== undefined
                  ? breakdown.weights[row.key]
                  : "—"}
              </td>
            </tr>
          ))}
          <tr>
            <td className="py-2 pr-3 font-semibold">Sources (n)</td>
            <td className="py-2 pr-3 tabular-nums font-semibold" colSpan={2}>
              {breakdown.n_sources ?? "—"}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function EvidenceList({ items, title }: { items: Evidence[]; title: string }) {
  if (!items.length) {
    return (
      <p className="text-[13px] muted">
        {title}: none recorded.
      </p>
    );
  }
  return (
    <ul className="flex flex-col gap-3">
      {items.map((item, index) => (
        <li key={item.id ?? index} className="card-soft p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wide muted">
            {item.kind ?? "evidence"} · {item.source ?? item.title ?? "unknown source"}
          </p>
          {item.place_name && (
            <p className="mt-1 text-[12px] muted2">Place: {item.place_name}</p>
          )}
          <p className="mt-2 text-[13px] leading-relaxed">{item.evidence_text ?? "—"}</p>
          {item.url && (
            <a
              href={item.url}
              target="_blank"
              rel="noreferrer"
              className="mt-2 inline-block text-[12px] font-semibold"
              style={{ color: "var(--blue)" }}
            >
              Source URL
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}

export default function AgentPatternDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [result, setResult] = useState<Loadable<PatternDetail> | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setResult({ state: "loading" });
    setNotice(null);
    const response = await apiGet<PatternDetail>(`/api/v1/agent/patterns/${id}`);
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({
        state: "error",
        message: failMessage(response.data, response.error ?? "Request failed"),
      });
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const setStatus = async (status: "verified" | "rejected") => {
    setBusy(true);
    setNotice(null);
    const response = await apiPatch<PatternDetail>(`/api/v1/agent/patterns/${id}`, {
      status,
    });
    setBusy(false);
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
      setNotice(`Status updated to ${status} in the Intelligent Layer.`);
      return;
    }
    setNotice(failMessage(response.data, response.error ?? "Update failed"));
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent / Patterns"
        title="Pattern candidate"
        lead="Evidence and confidence from the Intelligent Layer. Verify or Reject writes to that service only."
        actions={
          <Link href="/agent/patterns" className="btn-secondary text-[13px]">
            Back to list
          </Link>
        }
      />

      {result === null || result.state === "loading" ? (
        <Loading label="Loading candidate…" />
      ) : result.state === "error" ? (
        <ErrorBox message={result.message} />
      ) : (
        <>
          <Section
            title="Summary"
            hint={`Status: ${result.value.status}`}
          >
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="text-[11px] font-semibold muted">Mineral</dt>
                <dd className="mt-0.5 text-sm font-bold">
                  {result.value.mineral_name ?? result.value.mineral_name_raw ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold muted">Place</dt>
                <dd className="mt-0.5 text-sm font-bold">{result.value.place_name ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold muted">Score</dt>
                <dd className="mt-0.5 text-sm font-bold tabular-nums">
                  {typeof result.value.confidence_score === "number"
                    ? result.value.confidence_score.toFixed(4)
                    : "—"}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold muted">Source count</dt>
                <dd className="mt-0.5 text-sm font-bold tabular-nums">
                  {result.value.source_count}
                </dd>
              </div>
            </dl>
            {result.value.source_count < 2 && (
              <p className="mt-3 text-[12px] font-semibold" style={{ color: "var(--red)" }}>
                Two-source rule: this candidate reports fewer than two sources and should not
                exist.
              </p>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={() => void setStatus("verified")}
                data-testid="verify-button"
              >
                Verify
              </button>
              <button
                type="button"
                className="btn-secondary"
                disabled={busy}
                onClick={() => void setStatus("rejected")}
                data-testid="reject-button"
              >
                Reject
              </button>
            </div>
            {notice && (
              <p className="mt-3 text-[12.5px] font-medium" role="status" data-testid="patch-notice">
                {notice}
              </p>
            )}
          </Section>

          {result.value.confidence_breakdown && (
            <Section
              title="Confidence breakdown"
              hint={result.value.correlation_method ?? undefined}
            >
              <BreakdownTable breakdown={result.value.confidence_breakdown} />
            </Section>
          )}

          <Section title="Supporting evidence" hint="Verbatim, with source URLs">
            <EvidenceList items={result.value.supporting_documents ?? []} title="Supporting" />
          </Section>

          <Section title="Contradicting evidence" hint="None recorded means none, not zero risk">
            <EvidenceList
              items={result.value.contradicting_documents ?? []}
              title="Contradicting"
            />
          </Section>
        </>
      )}
    </div>
  );
}
