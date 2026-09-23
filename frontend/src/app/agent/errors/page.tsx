"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  ErrorBox,
  FilterBar,
  Loading,
  PageHeader,
  Section,
  type Loadable,
} from "@/components/common";
import { apiGet } from "@/lib/api-client";

/**
 * Ingest error log from the Intelligent Layer. Honest empty state names the filter.
 */

type ErrorRow = {
  id: string;
  run_id: string;
  row_index?: number | null;
  reason?: string | null;
  raw_row?: unknown;
  occurred_at?: string | null;
};

type ErrorsResponse = {
  count?: number;
  total?: number;
  run_id?: string | null;
  items?: ErrorRow[];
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

function formatTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toISOString().replace("T", " ").slice(0, 19);
}

export default function AgentErrorsPage() {
  const [runId, setRunId] = useState("");
  const [result, setResult] = useState<Loadable<ErrorsResponse> | null>(null);

  const load = useCallback(async () => {
    setResult({ state: "loading" });
    const params = new URLSearchParams({ limit: "100" });
    if (runId.trim()) params.set("run_id", runId.trim());
    const response = await apiGet<ErrorsResponse>(`/api/v1/agent/errors?${params.toString()}`);
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({
        state: "error",
        message: failMessage(response.data, response.error ?? "Request failed"),
      });
    }
  }, [runId]);

  useEffect(() => {
    void load();
  }, [load]);

  const filterLabel = runId.trim() ? `run_id=${runId.trim()}` : "all runs";
  const items = result?.state === "loaded" ? (result.value.items ?? []) : [];

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent / Errors"
        title="Ingest errors"
        lead="Persisted historical-ingest failures from the Intelligent Layer. Rows are written by that service's ingest path, not by this platform."
        actions={
          <Link href="/agent" className="btn-secondary text-[13px]">
            Back to Agent
          </Link>
        }
      />

      <FilterBar>
        <label className="flex min-w-0 flex-1 flex-col gap-1.5" style={{ minWidth: 280 }}>
          <span className="text-[11px] font-semibold muted">Filter by run_id</span>
          <input
            className="input"
            value={runId}
            onChange={(event) => setRunId(event.target.value)}
            placeholder="UUID of an ingest run"
            aria-label="Filter by run_id"
          />
        </label>
        <button type="button" className="btn-primary" onClick={() => void load()}>
          Apply
        </button>
      </FilterBar>

      <Section title="Failures" hint={`Filter: ${filterLabel}`}>
        {result === null || result.state === "loading" ? (
          <Loading label="Loading ingest errors…" />
        ) : result.state === "error" ? (
          <ErrorBox message={result.message} />
        ) : items.length === 0 ? (
          <p className="text-[13px] muted" data-testid="errors-empty">
            No ingest errors match the filter in effect: {filterLabel}.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b text-[11px] uppercase tracking-wide muted">
                  <th className="py-2 pr-3">Occurred</th>
                  <th className="py-2 pr-3">Run id</th>
                  <th className="py-2 pr-3">Row</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => (
                  <tr key={row.id} className="border-b last:border-0 align-top">
                    <td className="py-2.5 pr-3 whitespace-nowrap">{formatTime(row.occurred_at)}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11.5px]">{row.run_id}</td>
                    <td className="py-2.5 pr-3 tabular-nums">{row.row_index ?? "—"}</td>
                    <td className="py-2.5">{row.reason ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
