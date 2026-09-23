"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  ErrorBox,
  FilterBar,
  FilterSelect,
  Loading,
  PageHeader,
  Section,
  type Loadable,
} from "@/components/common";
import { apiGet } from "@/lib/api-client";

/**
 * Pattern candidates from the Intelligent Layer.
 * Columns: mineral, place, score, source count, status.
 * Source count < 2 must not appear — the two-source rule is inviolable.
 */

type PatternRow = {
  id: string;
  mineral_name?: string | null;
  mineral_name_raw?: string | null;
  place_name?: string | null;
  confidence_score?: number | null;
  status: string;
  source_count: number;
  created_at?: string | null;
};

type PatternsResponse = {
  status_filter?: string;
  count?: number;
  total?: number;
  items?: PatternRow[];
  error?: { message?: string; detail?: string };
  _via?: string;
};

const STATUS_OPTIONS = [
  { key: "pending", label: "Pending" },
  { key: "verified", label: "Verified" },
  { key: "rejected", label: "Rejected" },
  { key: "all", label: "All" },
];

function statusPill(status: string) {
  const cls =
    status === "verified" ? "pill-green" : status === "rejected" ? "pill-red" : "pill-amber";
  return <span className={`pill ${cls}`}>{status}</span>;
}

function failMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const err = (body as { error?: { message?: string; detail?: string } }).error;
    if (err?.detail) return err.detail;
    if (err?.message) return err.message;
  }
  return fallback;
}

export default function AgentPatternsPage() {
  const [status, setStatus] = useState("pending");
  const [result, setResult] = useState<Loadable<PatternsResponse> | null>(null);

  const load = useCallback(async () => {
    setResult({ state: "loading" });
    const query = status === "all" ? "all" : status;
    const response = await apiGet<PatternsResponse>(
      `/api/v1/agent/patterns?status=${encodeURIComponent(query)}&limit=100&offset=0`,
    );
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({
        state: "error",
        message: failMessage(response.data, response.error ?? "Request failed"),
      });
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  const filterLabel =
    STATUS_OPTIONS.find((option) => option.key === status)?.label ?? status;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent / Patterns"
        title="Pattern candidates"
        lead="Deterministic historical and scientific correlations from the Intelligent Layer. Every row carries evidence and a source count; candidates below two sources do not exist."
        actions={
          <Link href="/agent" className="btn-secondary text-[13px]">
            Back to Agent
          </Link>
        }
      />

      <FilterBar>
        <FilterSelect
          label="Status"
          value={status === "all" ? "all" : status}
          onChange={setStatus}
          options={STATUS_OPTIONS}
          placeholder="Pending"
        />
        <button type="button" className="btn-primary" onClick={() => void load()}>
          Refresh
        </button>
      </FilterBar>

      {result === null || result.state === "loading" ? (
        <Loading label="Loading pattern candidates…" />
      ) : result.state === "error" ? (
        <ErrorBox message={result.message} />
      ) : (
        <Section title="Candidates" hint={`Filter: ${filterLabel}`}>
          {(result.value.items ?? []).length === 0 ? (
            <p className="text-[13px] muted" data-testid="patterns-empty">
              No pattern candidates match the filter in effect: {filterLabel}.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b text-[11px] uppercase tracking-wide muted">
                    <th className="py-2 pr-3">Mineral</th>
                    <th className="py-2 pr-3">Place</th>
                    <th className="py-2 pr-3">Score</th>
                    <th className="py-2 pr-3">Sources</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2" />
                  </tr>
                </thead>
                <tbody>
                  {(result.value.items ?? []).map((row) => (
                    <tr key={row.id} className="border-b last:border-0">
                      <td className="py-2.5 pr-3 font-semibold">
                        {row.mineral_name ?? row.mineral_name_raw ?? "—"}
                      </td>
                      <td className="py-2.5 pr-3">{row.place_name ?? "—"}</td>
                      <td className="py-2.5 pr-3 tabular-nums">
                        {typeof row.confidence_score === "number"
                          ? row.confidence_score.toFixed(4)
                          : "—"}
                      </td>
                      <td className="py-2.5 pr-3 tabular-nums">{row.source_count}</td>
                      <td className="py-2.5 pr-3">{statusPill(row.status)}</td>
                      <td className="py-2.5 text-right">
                        <Link
                          href={`/agent/patterns/${row.id}`}
                          className="font-semibold"
                          style={{ color: "var(--blue)" }}
                        >
                          Open
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Section>
      )}
    </div>
  );
}
