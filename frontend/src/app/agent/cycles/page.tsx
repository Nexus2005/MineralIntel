"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ErrorBox, Loading, PageHeader, Section, type Loadable } from "@/components/common";
import { apiGet, apiPost } from "@/lib/api-client";

/**
 * Cycle logs + manual trigger. Disclaimer is verbatim and mandatory.
 */

export const MANUAL_TRIGGER_DISCLAIMER =
  "Manual cycle trigger. Continuous operation is a later phase.";

type Dossier = {
  candidate_id?: string;
  mineral?: string;
  place?: string;
  confidence?: number;
  source_count?: number;
  review_status?: string;
  correlation_method?: string;
};

type CycleRow = {
  id: string;
  started_at?: string | null;
  finished_at?: string | null;
  scanned_count?: number;
  extracted_signals?: number;
  resolved_entities?: number;
  candidates_created?: number;
  dossiers_generated?: number;
  status?: string;
  error_log?: unknown;
  dossiers?: Dossier[];
};

type CyclesResponse = {
  count?: number;
  items?: CycleRow[];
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

export default function AgentCyclesPage() {
  const [result, setResult] = useState<Loadable<CyclesResponse> | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setResult({ state: "loading" });
    const response = await apiGet<CyclesResponse>("/api/v1/agent/cycles?limit=20");
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({
        state: "error",
        message: failMessage(response.data, response.error ?? "Request failed"),
      });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const runCycle = async () => {
    setBusy(true);
    setNotice(null);
    const response = await apiPost<Record<string, unknown>>("/api/v1/agent/cycles/run", {});
    setBusy(false);
    if (response.ok) {
      setNotice("Cycle finished. Log refreshed below.");
      await load();
      return;
    }
    setNotice(failMessage(response.data, response.error ?? "Cycle failed"));
  };

  const items = result?.state === "loaded" ? (result.value.items ?? []) : [];

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent / Cycles"
        title="Agent cycles"
        lead="Inspect past manual cycles and trigger one on demand. No scheduler runs this service."
        actions={
          <Link href="/agent" className="btn-secondary text-[13px]">
            Back to Agent
          </Link>
        }
      />

      <Section title="Run a cycle" hint="Write path through the proxy">
        <p
          className="text-[13px] font-semibold"
          style={{ color: "var(--amber)" }}
          data-testid="manual-trigger-disclaimer"
        >
          {MANUAL_TRIGGER_DISCLAIMER}
        </p>
        <button
          type="button"
          className="btn-primary mt-3"
          disabled={busy}
          onClick={() => void runCycle()}
          data-testid="run-cycle-button"
        >
          {busy ? "Running…" : "Run cycle"}
        </button>
        {notice && (
          <p className="mt-3 text-[12.5px]" role="status">
            {notice}
          </p>
        )}
      </Section>

      <Section title="Recent cycles" hint="Limit 20">
        {result === null || result.state === "loading" ? (
          <Loading label="Loading cycle logs…" />
        ) : result.state === "error" ? (
          <ErrorBox message={result.message} />
        ) : items.length === 0 ? (
          <p className="text-[13px] muted" data-testid="cycles-empty">
            No cycle logs recorded yet. Filter: last 20 cycles.
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {items.map((row) => (
              <li key={row.id} className="card-soft p-4">
                <div className="flex flex-wrap items-center gap-2 text-[12px]">
                  <span className="pill pill-blue">{row.status ?? "unknown"}</span>
                  <span className="muted2">{formatTime(row.started_at)}</span>
                  <span className="ml-auto muted2">id {row.id.slice(0, 8)}…</span>
                </div>
                <dl className="mt-2 grid grid-cols-2 gap-2 text-[12.5px] sm:grid-cols-5">
                  <div>
                    <dt className="muted2">Scanned</dt>
                    <dd className="font-semibold tabular-nums">{row.scanned_count ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="muted2">Signals</dt>
                    <dd className="font-semibold tabular-nums">{row.extracted_signals ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="muted2">Resolved</dt>
                    <dd className="font-semibold tabular-nums">{row.resolved_entities ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="muted2">Candidates</dt>
                    <dd className="font-semibold tabular-nums">{row.candidates_created ?? 0}</dd>
                  </div>
                  <div>
                    <dt className="muted2">Dossiers</dt>
                    <dd className="font-semibold tabular-nums">{row.dossiers_generated ?? 0}</dd>
                  </div>
                </dl>
                {(row.dossiers ?? []).length > 0 && (
                  <div className="mt-3 border-t pt-3" style={{ borderColor: "var(--line-soft)" }}>
                    <p className="text-[11px] font-semibold uppercase tracking-wide muted">
                      Dossiers ({row.dossiers!.length})
                    </p>
                    <ul className="mt-2 flex flex-col gap-2">
                      {row.dossiers!.map((dossier, index) => (
                        <li
                          key={dossier.candidate_id ?? index}
                          className="rounded-lg border p-3 text-[12.5px]"
                          style={{ borderColor: "var(--line-soft)" }}
                        >
                          <span className="font-semibold">
                            {dossier.mineral ?? "—"} · {dossier.place ?? "—"}
                          </span>
                          <span className="ml-2 tabular-nums">
                            score{" "}
                            {typeof dossier.confidence === "number"
                              ? dossier.confidence.toFixed(4)
                              : "—"}
                          </span>
                          <span className="ml-2 muted2">
                            sources {dossier.source_count ?? "—"} · {dossier.review_status ?? "—"}
                          </span>
                          {dossier.candidate_id && (
                            <Link
                              href={`/agent/patterns/${dossier.candidate_id}`}
                              className="ml-2 font-semibold"
                              style={{ color: "var(--blue)" }}
                            >
                              Open
                            </Link>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
