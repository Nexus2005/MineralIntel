"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ErrorBox, Loading, PageHeader, Section, type Loadable } from "@/components/common";
import { apiGet } from "@/lib/api-client";

/**
 * Agent overview — Intelligent Layer health, version, and entry points.
 * Unreachable is a full-page honest error; no fixture, no cache, no mock.
 */

type HealthBody = {
  status?: string;
  env?: string;
  reachable?: boolean;
  error?: { code?: string; message?: string; detail?: string };
  _via?: string;
};

type VersionBody = {
  version?: string;
  service?: string;
  git_commit?: string | null;
  migration_head?: string | null;
  python_version?: string;
  _via?: string;
};

type PatternsBody = {
  count?: number;
  total?: number;
  items?: unknown[];
  status_filter?: string;
  _via?: string;
};

type CyclesBody = {
  count?: number;
  items?: { id?: string; started_at?: string | null; status?: string }[];
  _via?: string;
};

type ErrorsBody = {
  total?: number;
  count?: number;
  items?: unknown[];
  _via?: string;
};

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

export default function AgentOverviewPage() {
  const [health, setHealth] = useState<Loadable<HealthBody> | null>(null);
  const [version, setVersion] = useState<VersionBody | null>(null);
  const [pending, setPending] = useState<number | null>(null);
  const [cycles, setCycles] = useState<number | null>(null);
  const [errors, setErrors] = useState<number | null>(null);

  const load = useCallback(async () => {
    setHealth(null);
    const healthResult = await apiGet<HealthBody>("/api/v1/agent/health");
    if (!healthResult.ok || !healthResult.data) {
      setHealth({
        state: "error",
        message: failMessage(
          healthResult.data,
          healthResult.error ?? "Agent service unreachable",
        ),
      });
      return;
    }
    if (healthResult.data.reachable === false) {
      setHealth({
        state: "error",
        message: failMessage(healthResult.data, "Agent service unreachable"),
      });
      return;
    }
    setHealth({ state: "loaded", value: healthResult.data });

    const [versionResult, patternsResult, cyclesResult, errorsResult] = await Promise.all([
      apiGet<VersionBody>("/api/v1/agent/version"),
      apiGet<PatternsBody>("/api/v1/agent/patterns?status=pending&limit=1"),
      apiGet<CyclesBody>("/api/v1/agent/cycles?limit=1"),
      apiGet<ErrorsBody>("/api/v1/agent/errors?limit=1"),
    ]);
    if (versionResult.ok && versionResult.data) setVersion(versionResult.data);
    if (patternsResult.ok && patternsResult.data) {
      const value =
        typeof patternsResult.data.total === "number"
          ? patternsResult.data.total
          : (patternsResult.data.count ?? null);
      setPending(value);
    }
    if (cyclesResult.ok && cyclesResult.data) {
      setCycles(
        typeof cyclesResult.data.count === "number"
          ? cyclesResult.data.count
          : (cyclesResult.data.items?.length ?? null),
      );
    }
    if (errorsResult.ok && errorsResult.data) {
      setErrors(
        typeof errorsResult.data.total === "number"
          ? errorsResult.data.total
          : (errorsResult.data.count ?? null),
      );
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (health === null || health.state === "loading") {
    return (
      <div className="flex flex-col gap-5">
        <PageHeader
          eyebrow="Agent"
          title="Agent"
          lead="Historical and scientific pattern review, cycle inspection, and ingest errors from the Intelligent Layer. Distinct from the Intelligence Lab research workspace."
        />
        <Loading label="Contacting Intelligent Layer…" />
      </div>
    );
  }

  if (health.state === "error") {
    return (
      <div className="flex flex-col gap-5">
        <PageHeader
          eyebrow="Agent"
          title="Agent"
          lead="Historical and scientific pattern review, cycle inspection, and ingest errors from the Intelligent Layer. Distinct from the Intelligence Lab research workspace."
        />
        <div
          role="alert"
          className="card border-[var(--red)] bg-[var(--red-soft)] p-6"
          data-testid="agent-unreachable"
        >
          <p className="text-sm font-bold" style={{ color: "var(--red)" }}>
            Agent service unreachable
          </p>
          <p className="mt-2 text-[13px] leading-relaxed" data-testid="agent-unreachable-detail">
            {health.message}
          </p>
          <p className="mt-2 text-[12px] muted2">
            The rest of MineralIntel is unaffected. The Intelligence Lab does not use this
            connection.
          </p>
        </div>
      </div>
    );
  }

  const healthBody = health.value;

  const links = [
    { href: "/agent/patterns", label: "Pattern candidates", hint: "List, filter, verify or reject" },
    { href: "/agent/cycles", label: "Agent cycles", hint: "Logs and manual cycle trigger" },
    { href: "/agent/errors", label: "Ingest errors", hint: "Historical ingest failure log" },
  ];

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent"
        title="Agent"
        lead="Read-and-trigger surface for the Intelligent Layer. Pattern review and manual cycles only; continuous operation is a later phase."
      />

      <Section title="Service status" hint="Live from the Intelligent Layer">
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="card-soft p-4">
            <dt className="text-[11px] font-semibold muted">Health</dt>
            <dd className="mt-1 text-sm font-bold" data-testid="agent-health-status">
              {healthBody.status ?? "unknown"}
            </dd>
          </div>
          <div className="card-soft p-4">
            <dt className="text-[11px] font-semibold muted">Version</dt>
            <dd className="mt-1 text-sm font-bold">
              {version?.version ?? "—"}
              {version?.migration_head ? (
                <span className="mt-0.5 block text-[11px] font-medium muted2">
                  head {version.migration_head}
                </span>
              ) : null}
            </dd>
          </div>
          <div className="card-soft p-4">
            <dt className="text-[11px] font-semibold muted">Pending candidates</dt>
            <dd className="mt-1 text-sm font-bold">
              {pending === null ? "—" : pending.toLocaleString()}
            </dd>
          </div>
          <div className="card-soft p-4">
            <dt className="text-[11px] font-semibold muted">Cycle logs / ingest errors</dt>
            <dd className="mt-1 text-sm font-bold">
              {cycles === null ? "—" : cycles} / {errors === null ? "—" : errors}
            </dd>
          </div>
        </dl>
        <p className="mt-3 text-[11.5px] muted2" data-testid="agent-via">
          Source: Intelligent Layer ({healthBody._via === "intelligent_layer" ? "proxied" : "unknown"})
        </p>
      </Section>

      <Section title="Sections">
        <ul className="flex flex-col gap-2">
          {links.map((link) => (
            <li key={link.href}>
              <Link
                href={link.href}
                className="card-soft flex items-baseline justify-between gap-3 p-4 hover:-translate-y-0.5"
              >
                <span className="text-[13.5px] font-bold">{link.label}</span>
                <span className="text-[12px] muted2">{link.hint}</span>
              </Link>
            </li>
          ))}
        </ul>
      </Section>
    </div>
  );
}
