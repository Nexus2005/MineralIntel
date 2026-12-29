"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { FilterBar, FilterSelect } from "@/components/common";
import { apiGet } from "@/lib/api-client";
import type { FacetsResponse, SearchItem, SearchResponse } from "@/lib/types";

const DOC_TYPES = [
  { key: "paper", label: "Paper" },
  { key: "patent", label: "Patent" },
  { key: "report", label: "Report" },
  { key: "project", label: "Project" },
  { key: "geological", label: "Geological" },
  { key: "dataset", label: "Dataset" },
];

const SORTS = [
  { key: "relevance", label: "Relevance" },
  { key: "date_desc", label: "Newest first" },
  { key: "date_asc", label: "Oldest first" },
  { key: "title", label: "Title A-Z" },
];

const PAGE_SIZE = 20;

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
  offset?: number;
};

function ResultCard({ item }: { item: SearchItem }) {
  const year = item.publication_date ? item.publication_date.slice(0, 4) : "—";
  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="pill pill-blue">{item.document_type}</span>
        <span className="pill pill-gray">{item.source.name}</span>
        <span className="ml-auto text-[11px] font-semibold muted2">{year}</span>
      </div>
      <h3 className="mt-3 text-[15px] font-bold leading-snug">{item.title}</h3>
      {item.abstract ? (
        <p className="mt-2 line-clamp-2 text-[13px] leading-relaxed muted">{item.abstract}</p>
      ) : (
        <p className="mt-2 text-[13px] leading-relaxed muted2">—</p>
      )}
      <p className="mt-3 text-[11.5px] muted2">{item.doi ? `DOI ${item.doi}` : "DOI —"}</p>
      <Link
        href={`/documents/${item.id}`}
        className="mt-2 inline-block text-[12px] font-semibold"
        style={{ color: "var(--blue)" }}
      >
        View details
      </Link>
    </div>
  );
}
export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [docType, setDocType] = useState("");
  const [mineral, setMineral] = useState("");
  const [technology, setTechnology] = useState("");
  const [organisation, setOrganisation] = useState("");
  const [yearFrom, setYearFrom] = useState("");
  const [yearTo, setYearTo] = useState("");
  const [sort, setSort] = useState("relevance");
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [result, setResult] = useState<SearchState>({ state: "idle" });
  const [executed, setExecuted] = useState<Executed | null>(null);

  useEffect(() => {
    void (async () => {
      const response = await apiGet<FacetsResponse>("/api/v1/facets");
      if (response.ok && response.data) setFacets(response.data);
    })();
  }, []);

  const runSearch = useCallback(async (params: Executed & { offset?: number }) => {
    setResult({ state: "loading" });
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    if (params.document_type) search.set("document_type", params.document_type);
    if (params.year_from) search.set("year_from", params.year_from);
    if (params.year_to) search.set("year_to", params.year_to);
    if (params.sort) search.set("sort", params.sort);
    search.set("limit", String(PAGE_SIZE));
    if (params.offset) search.set("offset", String(params.offset));
    const response = await apiGet<SearchResponse>(`/api/v1/search?${search.toString()}`);
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
      setExecuted(params);
    } else {
      setResult({ state: "error", message: response.error ?? "Search failed" });
    }
  }, []);

  useEffect(() => {
    const initial = new URLSearchParams(window.location.search);
    const q = initial.get("q") ?? "";
    if (q) {
      setQuery(q);
      void runSearch({ q, document_type: "", year_from: "", year_to: "", sort: "relevance" });
    }
  }, [runSearch]);

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="display-xl">Search</h1>
        <p className="mt-1.5 text-[13px] muted">Full-text search across the indexed corpus.</p>
      </div>
      <FilterBar>
        <label className="flex min-w-0 flex-[2] flex-col gap-1.5" style={{ minWidth: 220 }}>
          <span className="text-[11px] font-semibold muted">Query</span>
          <input className="input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="lithium batteries…" />
        </label>
        <FilterSelect label="Document type" value={docType} onChange={setDocType} placeholder="All types"
          options={DOC_TYPES} />
        <FilterSelect label="Mineral" value={mineral} onChange={setMineral} placeholder="Any mineral"
          options={(facets?.minerals ?? []).map((m) => ({ key: m.id, label: m.name }))} />
        <FilterSelect label="Technology" value={technology} onChange={setTechnology} placeholder="Any technology"
          options={(facets?.technologies ?? []).map((m) => ({ key: m.id, label: m.name }))} />
        <FilterSelect label="Organisation" value={organisation} onChange={setOrganisation} placeholder="Any organisation"
          options={(facets?.organisations ?? []).map((m) => ({ key: m.id, label: m.name }))} />
        <label className="flex min-w-0 flex-1 flex-col gap-1.5" style={{ minWidth: 110 }}>
          <span className="text-[11px] font-semibold muted">Year from</span>
          <input className="input" value={yearFrom} inputMode="numeric"
            onChange={(e) => setYearFrom(e.target.value.replace(/[^0-9]/g, ""))} placeholder="2015" />
        </label>
        <label className="flex min-w-0 flex-1 flex-col gap-1.5" style={{ minWidth: 110 }}>
          <span className="text-[11px] font-semibold muted">Year to</span>
          <input className="input" value={yearTo} inputMode="numeric"
            onChange={(e) => setYearTo(e.target.value.replace(/[^0-9]/g, ""))} placeholder="2025" />
        </label>
        <FilterSelect label="Sort" value={sort} onChange={setSort} placeholder="Relevance" options={SORTS} />
        <button className="btn-primary" onClick={() => void runSearch({ q: query, document_type: docType, year_from: yearFrom, year_to: yearTo, sort })}>Search</button>
        <button className="btn-ghost" onClick={() => { setQuery(""); setDocType(""); setMineral(""); setTechnology(""); setOrganisation(""); setYearFrom(""); setYearTo(""); setSort("relevance"); setResult({ state: "idle" }); }}>Clear</button>
      </FilterBar>

      {result.state === "loading" && <p className="text-[12.5px] muted">Searching…</p>}
      {result.state === "error" && <div className="card-soft p-4 text-[12.5px]">{result.message}</div>}
      {result.state === "loaded" && (
        <div className="flex flex-col gap-4">
          <p className="text-[12.5px] muted">{result.value.total.toLocaleString()} result(s)</p>
          {result.value.items.map((item) => <ResultCard key={item.id} item={item} />)}
          <div className="flex items-center gap-2">
            <button className="btn-ghost" disabled={(executed?.offset ?? 0) === 0}
              onClick={() => executed && void runSearch({ ...executed, offset: Math.max(0, (executed.offset ?? 0) - PAGE_SIZE) })}>Previous</button>
            <button className="btn-ghost" disabled={result.value.items.length < PAGE_SIZE}
              onClick={() => executed && void runSearch({ ...executed, offset: (executed.offset ?? 0) + PAGE_SIZE })}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}