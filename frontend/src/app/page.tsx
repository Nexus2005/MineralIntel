"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";

import { apiGet, API_BASE } from "@/lib/api-client";
import type { DbHealthResponse, HealthResponse } from "@/lib/types";

type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

function StatusSection<T>({
  title,
  description,
  loadable,
  render,
}: {
  title: string;
  description: string;
  loadable: Loadable<T>;
  render: (value: T) => ReactNode;
}) {
  return (
    <section className="rounded border border-gray-300 p-4">
      <h2 className="font-medium">{title}</h2>
      <p className="mt-1 text-xs text-gray-600">{description}</p>
      <div className="mt-2 text-sm">
        {loadable.state === "loading" && <span>checking…</span>}
        {loadable.state === "error" && (
          <span className="text-red-700">unreachable — {loadable.message}</span>
        )}
        {loadable.state === "loaded" && render(loadable.value)}
      </div>
    </section>
  );
}

export default function DashboardPage() {
  const [health, setHealth] = useState<Loadable<HealthResponse>>({
    state: "loading",
  });
  const [dbHealth, setDbHealth] = useState<Loadable<DbHealthResponse>>({
    state: "loading",
  });

  const load = useCallback(async () => {
    setHealth({ state: "loading" });
    setDbHealth({ state: "loading" });

    const api = await apiGet<HealthResponse>("/api/v1/health");
    setHealth(
      api.ok && api.data
        ? { state: "loaded", value: api.data }
        : { state: "error", message: api.error ?? "unknown error" },
    );

    const db = await apiGet<DbHealthResponse>("/api/v1/health/db");
    if (db.data) {
      // A 503 still carries a useful body, so surface it as loaded data.
      setDbHealth({ state: "loaded", value: db.data });
    } else {
      setDbHealth({ state: "error", message: db.error ?? "unknown error" });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <main className="mx-auto max-w-3xl space-y-6 p-8">
      <header>
        <h1 className="text-2xl font-semibold">MineralIntel</h1>
        <p className="mt-1 text-sm text-gray-600">
          Evidence-backed intelligence for India&apos;s critical-minerals
          ecosystem. Not a mineral-deposit prediction system.
        </p>
        <p className="mt-2 text-xs text-gray-500">API base: {API_BASE}</p>
      </header>

      <StatusSection
        title="Backend status"
        description="GET /api/v1/health — liveness of the API process"
        loadable={health}
        render={(value) => (
          <span>
            {value.status} (env: {value.env ?? "unknown"})
          </span>
        )}
      />

      <StatusSection
        title="Database readiness"
        description="GET /api/v1/health/db — real connection to PostgreSQL"
        loadable={dbHealth}
        render={(value) =>
          value.status === "ok" ? (
            <span>
              {value.status} — database {value.database}, server{" "}
              {value.server_version}
            </span>
          ) : (
            <span className="text-red-700">
              {value.status} — {value.error_type}: {value.detail}
            </span>
          )
        }
      />

      <section className="rounded border border-dashed border-gray-400 p-4 text-sm text-gray-600">
        <h2 className="font-medium text-gray-800">Not built yet</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          <li>Search across ingested records (Phase 4)</li>
          <li>Record detail with source URL and provenance (Phase 4)</li>
          <li>Evidence graph of supported relationships (Phase 5)</li>
          <li>Evidence-grounded AI summary (Phase 8, optional)</li>
        </ul>
      </section>

      <button
        type="button"
        onClick={() => void load()}
        className="rounded border border-gray-400 px-3 py-1 text-sm"
      >
        Re-check
      </button>
    </main>
  );
}
