"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { apiGet } from "@/lib/api-client";
import type { DocumentDetail } from "@/lib/types";

type State =
  | { state: "loading" }
  | { state: "loaded"; value: DocumentDetail }
  | { state: "error"; message: string; status: number };

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="border-t border-[var(--line-soft)] py-3 first:border-t-0 first:pt-0">
      <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
        {label}
      </p>
      <div className="mt-1 text-[13.5px] leading-relaxed">{children}</div>
    </div>
  );
}

export default function DocumentDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id;
  const [state, setState] = useState<State>({ state: "loading" });
  const [showRaw, setShowRaw] = useState(false);

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    void (async () => {
      const response = await apiGet<DocumentDetail>(`/api/v1/documents/${id}`);
      if (cancelled) return;
      setState(
        response.ok && response.data
          ? { state: "loaded", value: response.data }
          : {
              state: "error",
              message: response.error ?? "Request failed",
              status: response.status,
            },
      );
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (state.state === "loading") {
    return <div className="card p-8 text-sm muted">Loading record…</div>;
  }

  if (state.state === "error") {
    return (
      <div className="space-y-5">
        <Link href="/search" className="text-[13px] font-semibold text-[var(--blue)]">
          ← Back to search
        </Link>
        <div className="card p-6">
          <h1 className="text-sm font-bold">
            {state.status === 404 ? "Record not found" : "Could not load record"}
          </h1>
          <p className="mt-1 text-sm muted">{state.message}</p>
          {state.status === 404 && (
            <p className="mt-1 text-xs muted2">
              This record ID is not in the database. Search for an existing record
              instead.
            </p>
          )}
        </div>
      </div>
    );
  }

  const doc = state.value;

  return (
    <div className="space-y-6">
      <Link href="/search" className="text-[13px] font-semibold text-[var(--blue)]">
        ← Back to search
      </Link>

      <div className="card p-6">
        <div className="flex flex-wrap items-center gap-2">
          <span className="pill pill-blue">{doc.document_type}</span>
          <span className="pill pill-gray">{doc.source.name}</span>
          <span className="pill pill-gray">{doc.processing_status}</span>
        </div>
        <h1 className="mt-3 text-[22px] font-bold leading-snug">{doc.title}</h1>
        {doc.abstract ? (
          <p className="mt-4 text-[14px] leading-relaxed muted">{doc.abstract}</p>
        ) : (
          <p className="mt-4 rounded-xl bg-[var(--accent-soft)] p-3 text-[13px] text-[var(--amber)]">
            No abstract was supplied by the source. Metadata and provenance are
            shown below; the full text is available at the original source link.
          </p>
        )}

        {doc.source_url && (
          <a
            href={doc.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-primary mt-5 inline-block"
          >
            Open original source ↗
          </a>
        )}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card p-6">
          <h2 className="text-sm font-bold">Provenance</h2>
          <div className="mt-3">
            <Field label="Source">{doc.source.name} ({doc.source.source_type})</Field>
            <Field label="Publication date">{doc.publication_date ?? "not supplied"}</Field>
            <Field label="DOI">
              {doc.doi ? (
                <a
                  className="text-[var(--blue)]"
                  href={`https://doi.org/${doc.doi}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {doc.doi} ↗
                </a>
              ) : (
                "—"
              )}
            </Field>
            <Field label="Patent number">{doc.patent_number ?? "—"}</Field>
            <Field label="Record ID">
              <code className="rounded bg-[var(--bg-soft)] px-1.5 py-0.5 text-[12px]">
                {doc.id}
              </code>
            </Field>
            <Field label="Original URL">
              <span className="break-all">{doc.source_url ?? "—"}</span>
            </Field>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Upstream metadata (as ingested)</h2>
            <button className="btn-ghost !px-3 !py-1.5 !text-xs" onClick={() => setShowRaw((v) => !v)}>
              {showRaw ? "Hide" : "Show"}
            </button>
          </div>
          <p className="mt-1 text-[11.5px] muted">
            Raw fields preserved exactly as received, so nothing upstream is lost.
          </p>
          {showRaw && (
            <pre className="mt-3 max-h-[420px] overflow-auto rounded-xl bg-[#0f1b2a] p-4 text-[11.5px] leading-relaxed text-[#d6e4f5]">
              {JSON.stringify(doc.raw_metadata ?? {}, null, 2)}
            </pre>
          )}
        </div>
      </div>

      <div className="card p-5">
        <p className="text-[11.5px] muted">
          This record is presented as retrieved from its source. MineralIntel does
          not assert that any mention constitutes a verified deposit, relationship,
          or scientific conclusion.
        </p>
      </div>
    </div>
  );
}