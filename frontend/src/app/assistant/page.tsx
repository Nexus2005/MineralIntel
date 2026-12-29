"use client";

import Link from "next/link";
import { useState } from "react";

import { apiPost } from "@/lib/api-client";
import type { AssistantResponse } from "@/lib/types";

const EXAMPLE_QUESTIONS = [
  "What lithium extraction methods appear in the indexed records?",
  "Which records discuss battery recycling?",
  "Summarise the environmental impacts documented for lithium extraction.",
];

const STATUS_LABEL: Record<AssistantResponse["status"], string> = {
  answered: "Answered from evidence",
  insufficient_evidence: "Insufficient evidence",
  ai_unavailable: "AI layer unavailable",
  error: "Request error",
};

function StatusPill({ status }: { status: AssistantResponse["status"] }) {
  const cls =
    status === "answered"
      ? "pill-green"
      : status === "insufficient_evidence"
        ? "pill-amber"
        : "pill-red";
  return <span className={`pill ${cls}`}>{STATUS_LABEL[status]}</span>;
}

export default function AssistantPage() {
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<AssistantResponse | null>(null);
  const [transportError, setTransportError] = useState<string | null>(null);

  async function ask(q: string) {
    const trimmed = q.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setTransportError(null);
    setResult(null);
    const response = await apiPost<AssistantResponse>("/api/v1/assistant/ask", {
      question: trimmed,
    });
    setBusy(false);
    if (response.data) {
      setResult(response.data);
    } else {
      setTransportError(response.error ?? "The API did not respond");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <span className="section-label">AI ASSISTANT</span>
        <h1 className="display-xl mt-4">Ask the evidence</h1>
        <p className="mt-2 max-w-3xl text-[14px] muted">
          Answers are generated <strong>only</strong> from records already in the
          database, and every claim is cited back to a real record you can open.
          When the retrieved evidence does not support an answer, the assistant
          says so instead of inventing one.
        </p>
      </div>

      <form
        className="card p-5"
        onSubmit={(event) => {
          event.preventDefault();
          void ask(question);
        }}
      >
        <textarea
          className="input min-h-[96px] resize-y"
          placeholder="Ask about a mineral, technology, method, institution, or regionâ€¦"
          value={question}
          maxLength={500}
          onChange={(event) => setQuestion(event.target.value)}
          aria-label="Question"
        />
        <div className="mt-3 flex items-center gap-3">
          <button className="btn-primary" type="submit" disabled={busy || !question.trim()}>
            {busy ? "Retrieving evidenceâ€¦" : "Ask"}
          </button>
          <span className="text-[11.5px] muted2">{question.length}/500</span>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {EXAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="pill pill-blue cursor-pointer"
              onClick={() => {
                setQuestion(q);
                void ask(q);
              }}
            >
              {q}
            </button>
          ))}
        </div>
      </form>

      {busy && (
        <div className="card p-8 text-sm muted">
          Searching the indexed records, then composing a cited answerâ€¦
        </div>
      )}

      {transportError && (
        <div className="card p-6">
          <h2 className="text-sm font-bold">Could not reach the API</h2>
          <p className="mt-1 text-sm muted">{transportError}</p>
          <p className="mt-1 text-xs muted2">
            Start the backend from <code className="rounded bg-[var(--bg-soft)] px-1.5 py-0.5">backend/</code>{" "}
            with <code className="rounded bg-[var(--bg-soft)] px-1.5 py-0.5">uvicorn app.main:app --port 8000</code>.
          </p>
        </div>
      )}

      {result && (
        <div className="space-y-5">
          <div className="card p-6">
            <div className="flex flex-wrap items-center gap-3">
              <StatusPill status={result.status} />
              {result.model && (
                <span className="pill pill-gray">{result.model}</span>
              )}
              {result.latency_ms != null && (
                <span className="text-[11.5px] muted2">{result.latency_ms} ms</span>
              )}
            </div>

            {result.answer && (
              <div className="mt-4 whitespace-pre-wrap text-[14px] leading-relaxed">
                {result.answer}
              </div>
            )}

            {result.message && (
              <div className="mt-4 rounded-xl bg-[var(--accent-soft)] p-4 text-[13px] leading-relaxed text-[var(--amber)]">
                {result.message}
              </div>
            )}

            <p className="mt-4 border-t border-[var(--line-soft)] pt-3 text-[11.5px] muted">
              The text above is model interpretation of the retrieved records
              below â€” not a verified scientific conclusion.
            </p>
          </div>

          {result.citations.length > 0 && (
            <div className="card p-6">
              <h2 className="text-sm font-bold">
                Citations ({result.citations.length})
              </h2>
              <p className="mt-1 text-[11.5px] muted">
                Validated against the retrieved set â€” any citation not present in
                the evidence is discarded before you see it.
              </p>
              <ul className="mt-3 space-y-2">
                {result.citations.map((citation) => (
                  <li key={citation.document_id}>
                    <Link
                      href={`/documents/${citation.document_id}`}
                      className="text-[13px] font-semibold text-[var(--blue)]"
                    >
                      {citation.title ?? citation.document_id} â†—
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.evidence.length > 0 && (
            <div className="card p-6">
              <h2 className="text-sm font-bold">
                Retrieved evidence ({result.evidence.length})
              </h2>
              <div className="mt-4 space-y-3">
                {result.evidence.map((item) => (
                  <div key={item.document_id} className="card-soft p-4">
                    <div className="flex items-center gap-2">
                      <span className="pill pill-gray">{item.source_name}</span>
                      <span className="text-[11px] font-semibold muted2">
                        {item.publication_date ?? "undated"}
                      </span>
                    </div>
                    <Link
                      href={`/documents/${item.document_id}`}
                      className="mt-2 block text-[13.5px] font-bold leading-snug hover:text-[var(--blue)]"
                    >
                      {item.title}
                    </Link>
                    <p className="mt-1.5 text-[12.5px] leading-relaxed muted">
                      {item.snippet}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}