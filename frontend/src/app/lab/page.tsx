"use client";

import { useCallback, useEffect, useState } from "react";

import {
  ErrorBox,
  FilterBar,
  FilterSelect,
  Loading,
  NoteLines,
  PageHeader,
  RecordRow,
  Section,
  type Loadable,
} from "@/components/common";
import { apiGet, apiPost } from "@/lib/api-client";
import type {
  FacetsResponse,
  ResearchRequest,
  ResearchSession,
  ResearchSessionPage,
} from "@/lib/types";

/**
 * MineralTech Intelligence Lab (Explorer).
 * A session runs synchronously inside the POST that asks for it, so the
 * page renders the returned session inline: summary, sections, frozen
 * evidence, and coverage notes. No PDF export, no monitors.
 */

const STATUS_LABEL: Record<string, { label: string; tone: string }> = {
  completed: { label: "Completed", tone: "pill pill-green" },
  insufficient_evidence: { label: "Insufficient evidence", tone: "pill pill-amber" },
  ai_unavailable: { label: "AI unavailable", tone: "pill pill-amber" },
  failed: { label: "Failed", tone: "pill pill-red" },
};

const FOCUS_OPTIONS = [
  { key: "evidence_review", label: "Evidence review" },
  { key: "technology_landscape", label: "Technology landscape" },
  { key: "gap_scan", label: "Gap scan" },
];

const SOURCE_OPTIONS = [
  { key: "patent", label: "Patents" },
  { key: "paper", label: "Papers" },
  { key: "report", label: "Reports" },
  { key: "project", label: "Projects" },
  { key: "geological", label: "Geological" },
  { key: "dataset", label: "Datasets" },
];

const TABS = [
  { key: "explorer", label: "Explorer" },
  { key: "assistant", label: "Research Assistant" },
  { key: "evidence", label: "Evidence Analysis" },
  { key: "report", label: "Report Generator" },
  { key: "monitoring", label: "Monitoring" },
];

const EXAMPLE_QUERIES = [
  "What does the corpus say about lithium in battery supply chains?",
  "Which technologies mention cobalt most in the evidence?",
  "Where are records thinnest for rare-earth processing?",
  "What do project records say about nickel extraction?",
];

function Icon({ d }: { d: string }) {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth={1.8} strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

export default function LabPage() {
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [history, setHistory] = useState<ResearchSessionPage | null>(null);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("evidence_review");
  const [mineralId, setMineralId] = useState("");
  const [docType, setDocType] = useState("");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [session, setSession] = useState<Loadable<ResearchSession> | null>(null);

  const loadHistory = useCallback(async () => {
    const response = await apiGet<ResearchSessionPage>(
      "/api/v1/research/sessions?limit=15",
    );
    if (response.ok && response.data) setHistory(response.data);
  }, []);

  useEffect(() => {
    void (async () => {
      const response = await apiGet<FacetsResponse>("/api/v1/facets");
      if (response.ok && response.data) setFacets(response.data);
    })();
    void loadHistory();
  }, [loadHistory]);

  const run = useCallback(
    async () => {
      const q = question.trim();
      if (!q || running) return;
      setRunning(true);
      setRunError(null);
      setSession({ state: "loading" });
      const payload: ResearchRequest = {
        question: q,
        analysis_mode: mode as ResearchRequest["analysis_mode"],
        max_records: 12,
        use_ai: true,
        filters: {
          mineral_id: mineralId || null,
          document_type: docType || null,
        },
      };
      const response = await apiPost<ResearchSession>("/api/v1/research/sessions", payload);
      if (response.ok && response.data) {
        setSession({ state: "loaded", value: response.data });
        void loadHistory();
      } else {
        setSession(null);
        setRunError(response.error ?? "the backend returned no body");
      }
      setRunning(false);
    },
    [question, mode, mineralId, docType, running, loadHistory],
  );

  const open = async (id: string) => {
    setSession({ state: "loading" });
    setRunError(null);
    const response = await apiGet<ResearchSession>(`/api/v1/research/sessions/${id}`);
    if (response.ok && response.data) {
      setSession({ state: "loaded", value: response.data });
    } else {
      setSession({ state: "error", message: response.error ?? "the backend returned no body" });
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Intelligence Lab"
        title="MineralTech Intelligence Lab"
        lead="Ask an evidence-grounded question. Each run retrieves corpus records and writes only from what was retrieved — the report renders inline below."
        actions={<span className="pill pill-blue">Beta</span>}
      />

      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Lab sections">
        {TABS.map((tab) =>
          tab.key === "explorer" ? (
            <span key={tab.key} role="tab" aria-selected="true" className="pill pill-blue">
              {tab.label}
            </span>
          ) : (
            <span key={tab.key} role="tab" aria-selected="false" title="Coming soon" className="pill pill-gray opacity-70">
              {tab.label}
            </span>
          ),
        )}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-5 lg:col-span-2">
          <Section title="Explorer" hint="A run finishes inside this request">
          <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
              Question
            </span>
            <textarea
              className="input min-h-[64px]"
              placeholder="e.g. What does the corpus say about lithium in battery supply chains?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1">
              <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                Analysis mode
              </span>
              <select className="input" value={mode} onChange={(e) => setMode(e.target.value)}>
                {FOCUS_OPTIONS.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
                Example questions
              </span>
              <select className="input" value="" onChange={(e) => e.target.value && setQuestion(e.target.value)}>
                <option value="">Pick an example…</option>
                {EXAMPLE_QUERIES.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </label>
          </div>
          <div>
            <button className="btn-primary" disabled={running || !question.trim()} onClick={() => void run()}>
              {running ? "Running…" : "Run session"}
            </button>
          </div>
          {runError && <ErrorBox message={runError} />}
          </div>
        </Section>

        {session?.state === "loading" && <Loading label="Retrieving records and writing the report..." />}
        {session?.state === "error" && <ErrorBox message={session.message} />}
        {session?.state === "loaded" && <SessionView value={session.value} />}

        <Section
          title="Session history"
          hint="Reports are frozen at run time — reopening one shows what was retrieved then"
        >
          {!history || history.items.length === 0 ? (
            <p className="text-[12.5px] muted">No sessions yet.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {history.items.map((item) => {
                const status = STATUS_LABEL[item.status] ?? {
                  label: item.status,
                  tone: "pill pill-gray",
                };
                return (
                  <li key={item.id} className="card-soft flex flex-wrap items-center gap-3 p-3">
                    <span className={status.tone}>{status.label}</span>
                    <span className="min-w-0 flex-1 truncate text-[12.5px] font-medium">
                      {item.question}
                    </span>
                    <span className="text-[11px] muted2">
                      {item.evidence_count} record(s)
                      {item.model ? ` · ${item.model}` : " · no AI"}
                    </span>
                    <button className="btn-ghost" onClick={() => void open(item.id)}>
                      Reopen
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Section>
        </div>
        <div className="flex min-w-0 flex-col gap-5">
          <Section title="Try an example" hint="Click to fill the question box">
            <div className="flex flex-col gap-2">
              {EXAMPLE_QUERIES.map((q) => (
                <button key={q} className="btn-ghost whitespace-normal text-left" onClick={() => setQuestion(q)}>{q}</button>
              ))}
            </div>
          </Section>
          <Section title="Scope" hint="Mineral + record type narrow the retrieval">
            <FilterBar>
              <FilterSelect label="Mineral" value={mineralId} onChange={setMineralId} placeholder="Any mineral"
                options={(facets?.minerals ?? []).map((m) => ({ key: m.id, label: m.name }))} />
              <FilterSelect label="Record type" value={docType} onChange={setDocType} placeholder="All types"
                options={SOURCE_OPTIONS} />
            </FilterBar>
          </Section>
        </div>
      </div>
    </div>
  );
}

function SessionView({ value }: { value: ResearchSession }) {
  const status = STATUS_LABEL[value.status] ?? { label: value.status, tone: "pill pill-gray" };
  return (
    <Section
      title="Report"
      hint={`${value.evidence_count} record(s) retrieved${value.model ? ` · model ${value.model}` : " · no AI model"}`}
    >
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className={status.tone}>{status.label}</span>
          <span className="text-[12px] font-semibold">{value.question}</span>
        </div>

        {value.status === "insufficient_evidence" && (
          <p className="text-[12.5px] leading-relaxed muted">
            The corpus returned nothing for this scope, so no report was written. Widen the
            filters and run again — the session is still saved below for the record.
          </p>
        )}
        {value.status === "ai_unavailable" && (
          <p className="text-[12.5px] leading-relaxed muted">
            Records were retrieved, but no AI model is configured, so there is no written
            prose. The evidence below is still the full retrieval result.
          </p>
        )}

        {value.summary && (
          <p className="card-soft p-4 text-[13px] leading-relaxed">{value.summary}</p>
        )}

        {value.sections.map((section) => (
          <div key={section.key}>
            <p className="text-[13px] font-bold">{section.heading}</p>
            <p className="mt-1 whitespace-pre-wrap text-[12.5px] leading-relaxed muted">
              {section.body}
            </p>
            {section.grounded_in && (
              <p className="mt-1 text-[11px] muted2">Grounded in: {section.grounded_in}</p>
            )}
            {section.generated && (
              <p className="mt-0.5 text-[10.5px] muted2">
                Written by a model from the retrieved records only.
              </p>
            )}
          </div>
        ))}

        {value.records.length > 0 && (
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
              Evidence — the records this report was built from
            </p>
            <div className="mt-2 flex flex-col gap-2.5">
              {value.records.map((record) => (
                <RecordRow key={record.id} record={record} />
              ))}
            </div>
          </div>
        )}

        {(value.coverage.length > 0 || value.messages.length > 0) && (
          <div className="card-soft p-4">
            <NoteLines notes={[...value.coverage, ...value.messages]} />
          </div>
        )}
      </div>
    </Section>
  );
}
