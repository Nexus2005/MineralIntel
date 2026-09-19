"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { apiGet, apiPost } from "@/lib/api-client";
import type {
  IngestionJobRow,
  JobsResponse,
  RunResponse,
  SourcesResponse,
} from "@/lib/types";

type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

function statusPill(status: string) {
  const cls =
    status === "succeeded"
      ? "pill-green"
      : status === "running" || status === "queued"
        ? "pill-blue"
        : status === "partial"
          ? "pill-amber"
          : "pill-red";
  return <span className={`pill ${cls}`}>{status}</span>;
}

function relative(iso: string | null): string {
  if (!iso) return "—";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "—";
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

const POLLABLE = new Set(["queued", "running"]);

export default function SourcesPage() {
  const [sources, setSources] = useState<Loadable<SourcesResponse>>({ state: "loading" });
  const [jobs, setJobs] = useState<JobsResponse | null>(null);
  const [query, setQuery] = useState("lithium extraction");
  const [country, setCountry] = useState("IN");
  const [limit, setLimit] = useState("25");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "warn" | "err"; text: string } | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(async () => {
    const [sourceResponse, jobResponse] = await Promise.all([
      apiGet<SourcesResponse>("/api/v1/sources"),
      apiGet<JobsResponse>("/api/v1/ingestion/jobs?limit=10"),
    ]);
    if (sourceResponse.ok && sourceResponse.data) {
      setSources({ state: "loaded", value: sourceResponse.data });
    } else {
      setSources({ state: "error", message: sourceResponse.error ?? "Request failed" });
    }
    if (jobResponse.ok && jobResponse.data) setJobs(jobResponse.data);
  }, []);

  useEffect(() => {
    void load();
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [load]);

  // Poll only while something is actually active — real job rows, no fake progress.
  useEffect(() => {
    const active = jobs?.items.some((job) => POLLABLE.has(job.status)) ?? false;
    if (active && !timer.current) {
      timer.current = setInterval(() => void load(), 4000);
    }
    if (!active && timer.current) {
      clearInterval(timer.current);
      timer.current = null;
    }
  }, [jobs, load]);

  async function startRun() {
    if (busy) return;
    setBusy(true);
    setNotice(null);
    const response = await apiPost<RunResponse>("/api/v1/ingestion/run", {
      query,
      country: country || null,
      limit: Number(limit) || 25,
    });
    setBusy(false);
    if (response.ok && response.data) {
      setNotice({
        kind: "ok",
        text: `Ingestion started — ${response.data.message}`,
      });
      void load();
    } else if (response.status === 409) {
      setNotice({ kind: "warn", text: response.error ?? "An identical run is already active." });
    } else {
      setNotice({ kind: "err", text: response.error ?? "Could not start ingestion." });
    }
  }

  const hasActiveJob = jobs?.items.some((job) => POLLABLE.has(job.status)) ?? false;

  return (
    <div className="space-y-6">
      <div>
        <span className="eyebrow">DATA SOURCES</span>
        <h1 className="heading-xl mt-4">Sources &amp; ingestion</h1>
        <p className="mt-2 max-w-3xl text-[14px] muted">
          Every source is a real connector. Running an ingestion fetches records
          from the upstream API and writes them with full provenance; identical
          re-runs update instead of duplicating.
        </p>
      </div>

      <div className="card p-5">
        <h2 className="text-sm font-bold">Run an ingestion</h2>
        <p className="mt-1 text-[12.5px] muted">
          Fetches from OpenAlex with your verified API key. The fetch runs in the
          background; counters below come straight from the job row.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-4">
          <input
            className="input sm:col-span-2"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Query, e.g. lithium extraction"
            aria-label="Ingestion query"
          />
          <input
            className="input"
            value={country}
            onChange={(e) => setCountry(e.target.value.toUpperCase().slice(0, 2))}
            placeholder="Country (IN)"
            aria-label="Country code"
          />
          <input
            className="input"
            value={limit}
            onChange={(e) => setLimit(e.target.value.replace(/[^0-9]/g, ""))}
            placeholder="Limit"
            aria-label="Record limit"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button className="btn-primary" onClick={() => void startRun()} disabled={busy || !query.trim()}>
            {busy ? "Starting…" : "Start ingestion"}
          </button>
          <button className="btn-ghost" onClick={() => void load()}>
            Refresh
          </button>
          {hasActiveJob && (
            <span className="pill pill-blue">a job is active — polling every 4s</span>
          )}
        </div>
        {notice && (
          <div
            className={`mt-4 rounded-xl p-3 text-[13px] ${
              notice.kind === "ok"
                ? "bg-[var(--green-soft)] text-[var(--green)]"
                : notice.kind === "warn"
                  ? "bg-[var(--amber-soft)] text-[var(--amber)]"
                  : "bg-[var(--red-soft)] text-[var(--red)]"
            }`}
          >
            {notice.text}
          </div>
        )}
        <p className="mt-4 border-t border-[#eef1f4] pt-3 text-[11.5px] muted">
          For large backfills or scheduled runs use the CLI:{" "}
          <code className="rounded bg-[#f4f6f8] px-1.5 py-0.5">
            python -m app.workers.ingest --query &quot;lithium extraction&quot; --limit 100
          </code>
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="flex items-center justify-between p-5">
          <div>
            <h2 className="text-sm font-bold">Configured sources</h2>
            <p className="mt-1 text-[12.5px] muted">
              Document counts and last-job status are live database values.
            </p>
          </div>
          {sources.state === "loaded" && (
            <span className="pill pill-gray">{sources.value.items.length} source(s)</span>
          )}
        </div>

        {sources.state === "loading" && <p className="px-5 pb-5 text-sm muted">Loading sources…</p>}
        {sources.state === "error" && (
          <p className="px-5 pb-5 text-sm text-[var(--red)]">{sources.message}</p>
        )}

        {sources.state === "loaded" && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-y border-[#eef1f4] bg-[#fafcfe] text-[11px] uppercase tracking-wider muted2">
                  <th className="px-5 py-2.5 font-semibold">Source</th>
                  <th className="px-5 py-2.5 font-semibold">Type</th>
                  <th className="px-5 py-2.5 font-semibold">Records</th>
                  <th className="px-5 py-2.5 font-semibold">Last run</th>
                  <th className="px-5 py-2.5 font-semibold">Last ingested</th>
                </tr>
              </thead>
              <tbody>
                {sources.value.items.map((source) => (
                  <tr key={source.id} className="border-b border-[#f4f6f8] last:border-0">
                    <td className="px-5 py-3">
                      <span className="font-semibold">{source.name}</span>
                      {source.base_url && (
                        <span className="mt-0.5 block truncate text-[11px] muted2">
                          {source.base_url}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 muted">{source.source_type}</td>
                    <td className="px-5 py-3 font-semibold">{source.document_count}</td>
                    <td className="px-5 py-3">
                      {source.last_job ? (
                        <span className="flex items-center gap-2">
                          {statusPill(source.last_job.status)}
                          <span className="text-[11px] muted2">
                            +{source.last_job.records_created ?? 0} new
                          </span>
                        </span>
                      ) : (
                        <span className="text-[11.5px] muted2">never run</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-[12px] muted">
                      {relative(source.last_ingested_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card overflow-hidden">
        <div className="p-5">
          <h2 className="text-sm font-bold">Recent ingestion jobs</h2>
          <p className="mt-1 text-[12.5px] muted">
            Real counters from the <code className="rounded bg-[#f4f6f8] px-1.5 py-0.5">ingestion_jobs</code>{" "}
            table — including failures and their error log.
          </p>
        </div>
        {!jobs ? (
          <p className="px-5 pb-5 text-sm muted">Loading jobs…</p>
        ) : jobs.items.length === 0 ? (
          <p className="px-5 pb-5 text-sm muted">No ingestion jobs have run yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-y border-[#eef1f4] bg-[#fafcfe] text-[11px] uppercase tracking-wider muted2">
                  <th className="px-5 py-2.5 font-semibold">Status</th>
                  <th className="px-5 py-2.5 font-semibold">Source</th>
                  <th className="px-5 py-2.5 font-semibold">Fetched</th>
                  <th className="px-5 py-2.5 font-semibold">Created</th>
                  <th className="px-5 py-2.5 font-semibold">Updated</th>
                  <th className="px-5 py-2.5 font-semibold">Unchanged</th>
                  <th className="px-5 py-2.5 font-semibold">Failed</th>
                  <th className="px-5 py-2.5 font-semibold">When</th>
                </tr>
              </thead>
              <tbody>
                {jobs.items.map((job) => (
                  <tr key={job.id} className="border-b border-[#f4f6f8] last:border-0">
                    <td className="px-5 py-3">{statusPill(job.status)}</td>
                    <td className="px-5 py-3 muted">{job.source_name ?? "—"}</td>
                    <td className="px-5 py-3 font-semibold">{job.records_fetched ?? 0}</td>
                    <td className="px-5 py-3">{job.records_created ?? 0}</td>
                    <td className="px-5 py-3">{job.records_updated ?? 0}</td>
                    <td className="px-5 py-3 muted">{job.records_unchanged ?? 0}</td>
                    <td className={`px-5 py-3 ${(job.records_failed ?? 0) > 0 ? "font-semibold text-[var(--red)]" : "muted"}`}>
                      {job.records_failed ?? 0}
                    </td>
                    <td className="px-5 py-3 text-[12px] muted">{relative(job.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}