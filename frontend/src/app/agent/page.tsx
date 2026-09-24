"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  ErrorBox,
  Loading,
  PageHeader,
  Section,
  type Loadable,
} from "@/components/common";
import { apiGet, apiPost } from "@/lib/api-client";

/**
 * Agent wizard: retrieve + list runs against the main platform, status from
 * the Intelligent Layer. No synthesis prose; steps 3–5 of the stepper stay
 * disabled until later phases.
 */

type HealthBody = {
  status?: string;
  reachable?: boolean;
  error?: { code?: string; message?: string; detail?: string };
  _via?: string;
};

type SourceOption = {
  key: string;
  label: string;
  enabled: boolean;
  document_count: number;
  reason: string | null;
};

type WizardConfig = {
  sources?: SourceOption[];
  no_synthesis_notice?: string;
  _via?: string;
};

type RunListItem = {
  run_id: string;
  query: string;
  document_count: number;
  sources: string[];
  created_at: string;
  status: string;
};

type RunsBody = {
  items?: RunListItem[];
  total?: number;
  _via?: string;
};

type RetrieveBody = {
  run_id: string;
  query: string;
  total_retrieved: number;
  _via?: string;
};

const EXAMPLE_CHIPS = [
  "Lithium extraction techniques",
  "Battery recycling technologies",
  "Indian patents on rare earth processing",
  "Cobalt recovery from spent batteries",
];

const DEPTH_OPTIONS = [
  { key: "quick", label: "Quick" },
  { key: "standard", label: "Standard (recommended)" },
  { key: "deep", label: "Deep" },
];

const TIME_RANGE_OPTIONS = [
  { key: "1y", label: "Last 1 year" },
  { key: "5y", label: "Last 5 years" },
  { key: "10y", label: "Last 10 years" },
  { key: "all", label: "All time" },
];

const TABS = [
  { href: "/agent", label: "Run Agent", active: true },
  { href: "/agent/patterns", label: "Patterns", active: false },
  { href: "/agent/cycles", label: "Cycles", active: false },
  { href: "/agent/errors", label: "Errors", active: false },
];

const STEPPER = [
  { n: 1, label: "Wizard input", live: true },
  { n: 2, label: "Document retrieval", live: true },
  { n: 3, label: "Grouping results", live: false },
  { n: 4, label: "Synthesis layer", live: false },
  { n: 5, label: "Report assembly", live: false },
];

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

function formatTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toISOString().replace("T", " ").slice(0, 19);
}

export default function AgentWizardPage() {
  const router = useRouter();
  const [health, setHealth] = useState<Loadable<HealthBody> | null>(null);
  const [config, setConfig] = useState<Loadable<WizardConfig> | null>(null);
  const [runs, setRuns] = useState<Loadable<RunsBody> | null>(null);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [depth, setDepth] = useState("standard");
  const [timeRange, setTimeRange] = useState("10y");
  const [maxDocuments, setMaxDocuments] = useState(100);
  const [includeViz, setIncludeViz] = useState(true);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [statusLabel, setStatusLabel] = useState<string | null>(null);

  const load = useCallback(async () => {
    setHealth(null);
    const healthResult = await apiGet<HealthBody>("/api/v1/agent/health");
    if (!healthResult.ok || !healthResult.data || healthResult.data.reachable === false) {
      setHealth({
        state: "error",
        message: failMessage(
          healthResult.data,
          healthResult.error ?? "Agent service unreachable",
        ),
      });
    } else {
      setHealth({ state: "loaded", value: healthResult.data });
    }

    const [configResult, runsResult] = await Promise.all([
      apiGet<WizardConfig>("/api/v1/agent/wizard-config"),
      apiGet<RunsBody>("/api/v1/agent/runs?limit=10"),
    ]);
    if (configResult.ok && configResult.data) {
      setConfig({ state: "loaded", value: configResult.data });
      const enabledKeys = (configResult.data.sources ?? [])
        .filter((s) => s.enabled && s.key !== "historical")
        .map((s) => s.key);
      setSelected(new Set(enabledKeys));
    } else {
      setConfig({
        state: "error",
        message: failMessage(configResult.data, configResult.error ?? "Config failed"),
      });
    }
    if (runsResult.ok && runsResult.data) {
      setRuns({ state: "loaded", value: runsResult.data });
    } else {
      setRuns({
        state: "error",
        message: failMessage(runsResult.data, runsResult.error ?? "Runs failed"),
      });
    }
  }, []);

  useEffect(() => {
    try {
      const prefill = sessionStorage.getItem("agent-rerun-query");
      if (prefill) {
        setQuery(prefill);
        sessionStorage.removeItem("agent-rerun-query");
      }
    } catch {
      /* ignore */
    }
    void load();
  }, [load]);

  const sources = config?.state === "loaded" ? (config.value.sources ?? []) : [];
  const trimmed = query.trim();
  const canRun = trimmed.length > 0 && trimmed.length <= 500 && !running;

  const toggleSource = (key: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const runAgent = useCallback(async () => {
    if (!canRun) return;
    setRunning(true);
    setRunError(null);
    setStatusLabel("Retrieving documents…");
    const response = await apiPost<RetrieveBody>("/api/v1/agent/retrieve", {
      query: trimmed,
      sources: Array.from(selected),
      depth,
      time_range: timeRange,
      max_documents: maxDocuments,
      include_visualizations: includeViz,
    });
    if (response.ok && response.data?.run_id) {
      setStatusLabel("Grouping results…");
      router.push(`/agent/runs/${response.data.run_id}`);
      return;
    }
    setStatusLabel(null);
    setRunError(
      failMessage(response.data, response.error ?? "Retrieve failed"),
    );
    setRunning(false);
  }, [canRun, trimmed, selected, depth, timeRange, maxDocuments, includeViz, router]);

  const healthState = health?.state;
  const statusCard = useMemo(() => {
    if (running) {
      return (
        <div data-testid="agent-status" className="card-soft p-4">
          <p className="text-[11px] font-semibold muted">Agent status</p>
          <p className="mt-1 text-sm font-bold" data-testid="agent-status-running">
            {statusLabel ?? "Running…"}
          </p>
        </div>
      );
    }
    if (healthState === "error") {
      return (
        <div
          className="card-soft border-[var(--red)] bg-[var(--red-soft)] p-4"
          data-testid="agent-unreachable"
        >
          <p className="text-[11px] font-semibold muted">Agent status</p>
          <p className="mt-1 text-sm font-bold" style={{ color: "var(--red)" }}>
            Agent service unreachable
          </p>
          <p className="mt-1 text-[12px] leading-relaxed" data-testid="agent-unreachable-detail">
            {health?.state === "error" ? health.message : ""}
          </p>
        </div>
      );
    }
    if (healthState === "loaded") {
      return (
        <div className="card-soft p-4" data-testid="agent-status">
          <p className="text-[11px] font-semibold muted">Agent status</p>
          <p className="mt-1 text-sm font-bold" data-testid="agent-status-ready">
            Ready
          </p>
          <p className="mt-1 text-[11.5px] muted2">
            Main-platform retrieval available
            {health?.state === "loaded" && health.value.status
              ? ` · IL ${health.value.status}`
              : ""}
          </p>
        </div>
      );
    }
    return (
      <div className="card-soft p-4" data-testid="agent-status">
        <p className="text-[11px] font-semibold muted">Agent status</p>
        <p className="mt-1 text-sm font-bold muted2">Checking…</p>
      </div>
    );
  }, [running, statusLabel, healthState, health]);

  const runsItems =
    runs?.state === "loaded" ? (runs.value.items ?? []) : [];

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Agent"
        title="Agent wizard"
        lead="Retrieve real corpus documents and inspect database groupings. Synthesis and report assembly are later phases — this page never fabricates findings."
      />

      <nav className="flex flex-wrap gap-2" role="tablist" aria-label="Agent sections">
        {TABS.map((tab) =>
          tab.active ? (
            <span
              key={tab.href}
              role="tab"
              aria-selected="true"
              className="pill pill-blue"
              data-testid="tab-run-agent"
            >
              {tab.label}
            </span>
          ) : (
            <Link
              key={tab.href}
              href={tab.href}
              role="tab"
              aria-selected="false"
              className="pill pill-gray"
            >
              {tab.label}
            </Link>
          ),
        )}
      </nav>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Run an agent query" hint="FTS against the main platform corpus">
          <label className="flex flex-col gap-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
              Research question
            </span>
            <textarea
              className="input min-h-[96px]"
              maxLength={500}
              placeholder="e.g. Lithium extraction techniques"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              data-testid="agent-query"
              aria-label="Research question"
            />
            <span className="text-[11px] muted2" data-testid="query-counter">
              {query.length}/500
            </span>
          </label>

          <div className="mt-3 flex flex-wrap gap-2" data-testid="example-chips">
            {EXAMPLE_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                className="pill pill-gray"
                onClick={() => setQuery(chip)}
                data-testid={`chip-${chip.slice(0, 12).toLowerCase().replace(/\s+/g, "-")}`}
              >
                {chip}
              </button>
            ))}
          </div>

          <fieldset className="mt-4" data-testid="source-checkboxes">
            <legend className="text-[11px] font-semibold uppercase tracking-wider muted2">
              Sources
            </legend>
            {config?.state === "loading" || config === null ? (
              <Loading label="Loading source availability…" />
            ) : config.state === "error" ? (
              <ErrorBox message={config.message} />
            ) : (
              <ul className="mt-2 flex flex-col gap-1.5">
                {sources.map((source) => (
                  <li key={source.key}>
                    <label
                      className="flex items-start gap-2 text-[13px]"
                      title={source.enabled ? undefined : (source.reason ?? undefined)}
                      data-testid={`source-${source.key}`}
                    >
                      <input
                        type="checkbox"
                        checked={selected.has(source.key)}
                        disabled={!source.enabled || running}
                        onChange={() => toggleSource(source.key)}
                        aria-label={source.label}
                      />
                      <span>
                        {source.label}
                        {!source.enabled && (
                          <span className="ml-1 text-[11.5px] muted2">
                            — {source.reason ?? "Unavailable"}
                          </span>
                        )}
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </fieldset>

          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-semibold muted">Depth</span>
              <select
                className="input"
                value={depth}
                onChange={(e) => setDepth(e.target.value)}
                data-testid="depth-select"
              >
                {DEPTH_OPTIONS.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-semibold muted">Time range</span>
              <select
                className="input"
                value={timeRange}
                onChange={(e) => setTimeRange(e.target.value)}
                data-testid="time-range-select"
              >
                {TIME_RANGE_OPTIONS.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-semibold muted">Max documents</span>
              <input
                type="number"
                className="input"
                min={1}
                max={500}
                value={maxDocuments}
                onChange={(e) => {
                  const n = Number(e.target.value);
                  if (Number.isFinite(n)) setMaxDocuments(Math.min(500, Math.max(1, Math.trunc(n))));
                }}
                data-testid="max-documents"
              />
            </label>
          </div>

          <label className="mt-3 flex items-center gap-2 text-[13px]">
            <input
              type="checkbox"
              checked={includeViz}
              onChange={(e) => setIncludeViz(e.target.checked)}
              data-testid="include-visualizations"
            />
            Include Visualizations
            <span className="text-[11.5px] muted2">(stored on the run; charts are a later phase)</span>
          </label>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              className="btn-primary"
              disabled={!canRun}
              onClick={() => void runAgent()}
              data-testid="run-agent-button"
            >
              {running ? "Running…" : "Run Intelligence Agent"}
            </button>
            <span className="text-[12px] muted2">Estimated time: 30-60 seconds</span>
          </div>
          {runError && (
            <div className="mt-3">
              <ErrorBox message={runError} />
            </div>
          )}
        </Section>

        <div className="flex flex-col gap-5">
          {statusCard}

          <Section title="How it works" hint="Steps 3–5 are not implemented yet">
            <StepperList />
          </Section>

          <Section title="Recent Agent Runs" hint="Newest first">
            {runs === null || runs.state === "loading" ? (
              <Loading label="Loading runs…" />
            ) : runs.state === "error" ? (
              <ErrorBox message={runs.message} />
            ) : runsItems.length === 0 ? (
              <p className="text-[13px] muted" data-testid="runs-empty">
                No agent runs yet. Completed queries appear here with a View Result link.
              </p>
            ) : (
              <ul className="flex flex-col gap-2" data-testid="recent-runs">
                {runsItems.map((row) => (
                  <li key={row.run_id} className="card-soft flex flex-wrap items-baseline gap-2 p-3">
                    <span className="text-[13px] font-semibold">{row.query}</span>
                    <span className="text-[11.5px] muted2">
                      {row.document_count} docs · {formatTime(row.created_at)}
                    </span>
                    <Link
                      href={`/agent/runs/${row.run_id}`}
                      className="ml-auto text-[12.5px] font-semibold"
                      style={{ color: "var(--blue)" }}
                    >
                      View Result
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      </div>
    </div>
  );
}

function StepperList() {
  return (
    <ol className="flex flex-col gap-2" data-testid="stepper">
      {STEPPER.map((step) => (
        <li
          key={step.n}
          className={`flex items-center gap-2 text-[13px] ${
            step.live ? "font-semibold" : "opacity-55"
          }`}
          data-testid={`step-${step.n}`}
        >
          <span
            className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-bold ${
              step.live ? "bg-[var(--accent)] text-white" : "bg-[var(--line-soft)] muted"
            }`}
          >
            {step.n}
          </span>
          <span>{step.label}</span>
          {!step.live && (
            <span className="text-[11.5px] muted2">— Coming in a later phase.</span>
          )}
        </li>
      ))}
    </ol>
  );
}
