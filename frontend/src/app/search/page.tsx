"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { apiGet } from "@/lib/api-client";
import type { SearchItem, SearchResponse } from "@/lib/types";

const SORTS = [
  { key: "relevance", label: "Relevance" },
  { key: "date_desc", label: "Newest first" },
  { key: "date_asc", label: "Oldest first" },
  { key: "title", label: "Title A–Z" },
];

type SearchState =
  | { state: "idle" }
  | { state: "loading" }
  | { state: "loaded"; value: SearchResponse }
  | { state: "error"; message: string };

type Executed = {
  q: string;
  document_type: string;
  year_from: string;
  year_to: string;
  sort: string;
};

function ResultCard({ item }: { item: SearchItem }) {
  const year = item.publication_date?.slice(0, 4) ?? "—";
  return (
    <Link
      href={`/documents/${item.id}`}
      className="card block p-5 transition hover:-translate-y-0.5"
    >
      <div className="flex items-center gap-2">
        <span className="pill pill-blue">{item.document_type}</span>
        <span className="pill pill-gray">{item.source.name}</span>
        <span className="ml-auto text-[11px] font-semibold muted2">{year}</span>
      </div>
      <h3 className="mt-3 text-[15px] font-bold leading-snug">{item.title}</h3>
      {item.abstract && (
        <p className="mt-2 line-clamp-2 text-[13px] leading-relaxed muted">
          {item.abstract}
        </p>
      )}
      <div className="mt-3 flex items-center gap-3 text-[11.5px] muted2">
        {item.doi && <span>DOI {item.doi}</span>}
        {item.source_url && <span>↗ original source available</span>}
      </div>
    </Link>
  );
}

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [docType, setDocType] = useState("");
  const [yearFrom, setYearFrom] = useState("");
  const [yearTo, setYearTo] = useState("");
  const [sort, setSort] = useState("relevance");
  const [result, setResult] = useState<SearchState>({ state: "idle" });
  const [executed, setExecuted] = useState<Executed | null>(null);

  const runSearch = useCallback(
    async (params: Executed & { offset?: number }) => {
      setResult({ state: "loading" });
      const search = new URLSearchParams();
      if (params.q) search.set("q", params.q);
      if (params.document_type) search.set("document_type", params.document_type);
      if (params.year_from) search.set("year_from", params.year_from);
      if (params.year_to) search.set("year_to", params.year_to);
      if (params.sort) search.set("sort", params.sort);
      search.set("limit", "20");
      if (params.offset) search.set("offset", String(params.offset));
      const response = await apiGet<SearchResponse>(
        `/api/v1/search?${search.toString()}`,
      );
      if (response.ok && response.data) {
        setResult({ state: "loaded", value: response.data });
        setExecuted(params);
      } else {
        setResult({ state: "error", message: response.error ?? "Search failed" });
      }
    },
    [],
  );

  // Deep-link support: /search?q=... runs immediately on mount.
  useEffect(() => {
    const initial = new URLSearchParams(window.location.search);
    const q = initial.get("q") ?? "";
    if (q) {
      setQuery(q);
      void runSearch({ q, document_type: "", year_from: "", year_to: "", sort: "relevance" });
    }
  }, [runSearch]);

  return (
    <div className="space-y-6">
      <div>
        <span className="eyebrow">SEARCH</span>
        <h1 className="heading-xl mt-4">Search records</h1>
        <p className="mt-2 max-w-2xl text-[14px] muted">
          Full-text search across every ingested record. Results come from the
          live database — each one links to its original source.
        </p>
      </div>

      <form
        className="card p-5"
        onSubmit={(event) => {
          event.preventDefault();
          void runSearch({ q: query, document_type: docType, year_from: yearFrom, year_to: yearTo, sort });
        }}
      >
        <div className="flex flex-col gap-3 lg:flex-row">
          <input
            className="input lg:flex-1"
            placeholder="e.g. lithium extraction, cobalt recycling…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <button className="btn-primary lg:w-40" type="submit">
            Search
          </button>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-4">
          <select className="input" value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Record type">
            <option value="">Any type</option>
            <option value="paper">Paper</option>
            <option value="patent">Patent</option>
            <option value="report">Report</option>
            <option value="project">Project</option>
            <option value="geological">Geological</option>
          </select>
          <input className="input" placeholder="Year from" inputMode="numeric" value={yearFrom} onChange={(e) => setYearFrom(e.target.value.replace(/[^0-9]/g, ""))} aria-label="Year from" />
          <input className="input" placeholder="Year to" inputMode="numeric" value={yearTo} onChange={(e) => setYearTo(e.target.value.replace(/[^0-9]/g, ""))} aria-label="Year to" />
          <select className="input" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort order">
            {SORTS.map((s) => (
              <option key={s.key} value={s.key}>{s.label}</option>
            ))}
          </select>
        </div>
      </form>

      {result.state === "loading" && (
        <div className="card p-8 text-sm muted">Searching…</div>
      )}

      {result.state === "error" && (
        <div className="card p-6">
          <h2 className="text-sm font-bold">Search failed</h2>
          <p className="mt-1 text-sm muted">{result.message}</p>
        </div>
      )}
      {result.state === "loaded" && (
        <>
          <p className="text-[13px] muted">
            <strong className="text-[var(--ink)]">{result.value.total}</strong>{" "}
            record(s) matched
            {executed?.q ? <> for “{executed.q}”</> : <> (browse all)</>}
            {result.value.total > result.value.items.length && (
              <>
                {" "}· showing {result.value.offset + 1}–
                {result.value.offset + result.value.items.length}
              </>
            )}
          </p>
          {result.value.items.length === 0 ? (
            <div className="card p-8 text-center">
              <p className="text-sm font-semibold">No records matched.</p>
              <p className="mt-1 text-sm muted">
                Try broader keywords, or ingest more data from Data sources.
              </p>
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {result.value.items.map((item) => (
                <ResultCard key={item.id} item={item} />
              ))}
            </div>
          )}
          {result.value.total > result.value.items.length && (
            <div className="flex gap-3">
              <button
                className="btn-ghost"
                disabled={(result.value.offset ?? 0) === 0}
                onClick={() =>
                  executed &&
                  void runSearch({
                    ...executed,
                    offset: Math.max(0, (result.value.offset ?? 0) - 20),
                  })
                }
              >
                ← Previous
              </button>
              <button
                className="btn-ghost"
                disabled={
                  (result.value.offset ?? 0) + result.value.items.length >=
                  result.value.total
                }
                onClick={() =>
                  executed &&
                  void runSearch({
                    ...executed,
                    offset: (result.value.offset ?? 0) + 20,
                  })
                }
              >
                Next →
              </button>
            </div>
          )}
        </>
      )}

      {result.state === "idle" && (
        <div className="card p-8 text-sm muted">
          Enter a query above, or add{" "}
          <code className="rounded bg-[#f4f6f8] px-1.5 py-0.5">?q=lithium</code>{" "}
          to the URL.
        </div>
      )}
    </div>
  );
}
