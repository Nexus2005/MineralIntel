"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { apiGet } from "@/lib/api-client";
import type { MetricsResponse } from "@/lib/types";

type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

type Health = { status: string; env?: string };
type DbHealth = {
  status: string;
  database?: string;
  server_version?: string;
  error_type?: string;
  detail?: string;
};

function HealthPill({
  label,
  loadable,
}: {
  label: string;
  loadable: Loadable<Health | DbHealth>;
}) {
  if (loadable.state === "loading") {
    return (
      <div className="card-soft flex items-center gap-2 px-3.5 py-2.5">
        <span className="h-2 w-2 animate-pulse rounded-full bg-[#c4d2e2]" />
        <span className="text-xs font-medium muted">checking…</span>
      </div>
    );
  }
  const ok = loadable.state === "loaded" && loadable.value.status === "ok";
  const detail =
    loadable.state === "loaded"
      ? "database" in loadable.value && loadable.value.database
        ? `${loadable.value.database} · ${loadable.value.server_version ?? ""}`
        : `env ${"env" in loadable.value ? (loadable.value.env ?? "?") : "?"}`
      : (loadable.message ?? "");
  return (
    <div className="card-soft flex items-center gap-2 px-3.5 py-2.5">
      <span
        className="h-2 w-2 rounded-full"
        style={{ background: ok ? "var(--green)" : "var(--red)" }}
      />
      <span className="text-xs font-semibold">{label}</span>
      <span className="max-w-[240px] truncate text-xs muted">{detail}</span>
    </div>
  );
}

function MetricCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: number | string;
  sub: string;
}) {
  return (
    <div className="card p-5">
      <p className="text-[12px] font-semibold uppercase tracking-wider muted2">
        {label}
      </p>
      <p className="mt-2 text-[34px] font-bold leading-none tracking-tight">
        {value}
      </p>
      <p className="mt-2 text-xs muted">{sub}</p>
    </div>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const [health, setHealth] = useState<Loadable<Health>>({ state: "loading" });
  const [dbHealth, setDbHealth] = useState<Loadable<DbHealth>>({
    state: "loading",
  });
  const [metrics, setMetrics] = useState<Loadable<MetricsResponse>>({
    state: "loading",
  });
  const [query, setQuery] = useState("");

  const load = useCallback(async () => {
    setHealth({ state: "loading" });
    setDbHealth({ state: "loading" });
    setMetrics({ state: "loading" });

    const api = await apiGet<Health>("/api/v1/health");
    setHealth(
      api.ok && api.data
        ? { state: "loaded", value: api.data }
        : { state: "error", message: api.error ?? "unknown error" },
    );

    const db = await apiGet<DbHealth>("/api/v1/health/db");
    if (db.data) {
      // A 503 still carries a useful JSON body — surface it, don't hide it.
      setDbHealth({ state: "loaded", value: db.data });
    } else {
      setDbHealth({ state: "error", message: db.error ?? "unknown error" });
    }

    const m = await apiGet<MetricsResponse>("/api/v1/metrics");
    setMetrics(
      m.ok && m.data
        ? { state: "loaded", value: m.data }
        : { state: "error", message: m.error ?? "unknown error" },
    );
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const years = Object.entries(
    metrics.state === "loaded" ? metrics.value.documents_by_year : {},
  ).sort(([a], [b]) => a.localeCompare(b));
  const maxYear = Math.max(1, ...years.map(([, n]) => n));
  const byType = Object.entries(
    metrics.state === "loaded" ? metrics.value.documents_by_type : {},
  ).sort(([, a], [, b]) => b - a);
  const totalTyped = byType.reduce((sum, [, n]) => sum + n, 0) || 1;

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    const q = query.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="eyebrow">MineralIntel · Overview</span>
          <h1 className="heading-xl mt-3">Dashboard</h1>
          <p className="mt-2 max-w-xl text-sm muted">
            Evidence-backed intelligence for India&apos;s critical-minerals
            ecosystem. Every number below is a live count from PostgreSQL —
            nothing cached, nothing simulated.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <HealthPill label="API" loadable={health} />
          <HealthPill label="Database" loadable={dbHealth} />
        </div>
      </header>

      <form onSubmit={submitSearch} className="card flex flex-col gap-3 p-5 sm:flex-row">
        <input
          className="input flex-1"
          placeholder='Search ingested records — try "lithium extraction"'
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <button className="btn-primary sm:w-40" type="submit">
          Search records
        </button>
      </form>

      {metrics.state === "loaded" && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <MetricCard
              label="Indexed records"
              value={metrics.value.documents_total}
              sub="documents with full source provenance"
            />
            <MetricCard
              label="Active sources"
              value={metrics.value.sources_active}
              sub="connectors configured and enabled"
            />
            <MetricCard
              label="Ingestion jobs"
              value={metrics.value.jobs_total}
              sub="runs recorded in ingestion_jobs"
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-5">
            <div className="card p-5 lg:col-span-3">
              <div className="flex items-baseline justify-between">
                <h2 className="text-sm font-bold">Records by publication year</h2>
                <span className="text-[11px] muted2">
                  from documents.publication_date
                </span>
              </div>
              {years.length === 0 ? (
                <p className="mt-6 text-sm muted">
                  No dated records yet — run an ingestion from Data sources.
                </p>
              ) : (
                <div className="mt-5 flex h-44 items-end gap-3">
                  {years.map(([year, count]) => (
                    <div key={year} className="flex flex-1 flex-col items-center gap-2">
                      <span className="text-xs font-bold">{count}</span>
                      <div
                        className="w-full max-w-[64px] rounded-t-lg"
                        style={{
                          height: `${Math.max(6, (count / maxYear) * 100)}%`,
                          background:
                            "linear-gradient(180deg, var(--sky) 0%, var(--blue) 100%)",
                        }}
                      />
                      <span className="text-[11px] font-semibold muted2">
                        {year}
                      </span>
                    </div>
                  ))}
                </div>
              )}
              {metrics.value.documents_missing_year > 0 && (
                <p className="mt-4 text-[11.5px] muted">
                  + {metrics.value.documents_missing_year} record(s) with no
                  publication date are excluded from this chart.
                </p>
              )}
            </div>

            <div className="card p-5 lg:col-span-2">
              <h2 className="text-sm font-bold">Records by type</h2>
              {byType.length === 0 ? (
                <p className="mt-6 text-sm muted">No records yet.</p>
              ) : (
                <ul className="mt-4 space-y-3">
                  {byType.map(([type, count]) => (
                    <li key={type}>
                      <div className="flex justify-between text-xs font-semibold">
                        <span>{type}</span>
                        <span className="muted">{count}</span>
                      </div>
                      <div className="mt-1.5 h-2 rounded-full bg-[#eef2f7]">
                        <div
                          className="h-2 rounded-full"
                          style={{
                            width: `${(count / totalTyped) * 100}%`,
                            background: "var(--blue)",
                          }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-5 border-t border-[#eef1f4] pt-3 text-[11.5px] muted">
                Patent locations and paper counts are never treated as evidence
                of mineral deposits.
              </p>
            </div>
          </div>
        </>
      )}

      {metrics.state === "error" && (
        <div className="card p-6">
          <h2 className="text-sm font-bold">Metrics unavailable</h2>
          <p className="mt-1 text-sm muted">{metrics.message}</p>
          <p className="mt-1 text-xs muted">
            The API may be stopped. Start it from backend/ with{" "}
            <code className="rounded bg-[#f4f6f8] px-1.5 py-0.5">
              uvicorn app.main:app --port 8000
            </code>
          </p>
          <button className="btn-ghost mt-3" onClick={() => void load()}>
            Retry
          </button>
        </div>
      )}
    </div>
  );
}
