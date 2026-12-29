"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { FilterBar } from "@/components/common";
import { apiGet } from "@/lib/api-client";
import type { SearchItem, SearchResponse } from "@/lib/types";

const PAGE_SIZE = 20;

type State =
  | { state: "loading" }
  | { state: "loaded"; value: SearchResponse }
  | { state: "error"; message: string };

function PatentCard({ item }: { item: SearchItem }) {
  const year = item.publication_date ? item.publication_date.slice(0, 4) : "—";
  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="pill pill-blue">patent</span>
        <span className="pill pill-gray">{item.source.name}</span>
        <span className="ml-auto text-[11px] font-semibold muted2">{year}</span>
      </div>
      <h3 className="mt-3 text-[15px] font-bold leading-snug">{item.title}</h3>
      {item.patent_number && (
        <p className="mt-1.5 text-[12px] muted">Patent no. {item.patent_number}</p>
      )}
      {item.abstract && (
        <p className="mt-2 line-clamp-2 text-[13px] leading-relaxed muted">{item.abstract}</p>
      )}
      <Link href={`/documents/${item.id}`} className="mt-2 inline-block text-[12px] font-semibold" style={{ color: "var(--blue)" }}>
        View details
      </Link>
    </div>
  );
}

export default function PatentsPage() {
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [result, setResult] = useState<State>({ state: "loading" });

  const run = useCallback(async (params: { q: string; offset: number }) => {
    setResult({ state: "loading" });
    const search = new URLSearchParams();
    search.set("document_type", "patent");
    if (params.q) search.set("q", params.q);
    search.set("sort", "date_desc");
    search.set("limit", String(PAGE_SIZE));
    search.set("offset", String(params.offset));
    const response = await apiGet<SearchResponse>(`/api/v1/search?${search.toString()}`);
    if (response.ok && response.data) setResult({ state: "loaded", value: response.data });
    else setResult({ state: "error", message: response.error ?? "Patents failed to load" });
  }, []);

  useEffect(() => {
    void run({ q: "", offset: 0 });
  }, [run]);

  const apply = () => {
    setOffset(0);
    void run({ q, offset: 0 });
  };
  const page = (next: number) => {
    setOffset(next);
    void run({ q, offset: next });
  };

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="display-xl">Patents</h1>
        <p className="mt-1.5 text-[13px] muted">Patent records in the indexed corpus, newest first.</p>
      </div>
      <FilterBar>
        <label className="flex min-w-0 flex-[2] flex-col gap-1.5" style={{ minWidth: 220 }}>
          <span className="text-[11px] font-semibold muted">Search patents</span>
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="lithium extraction…" onKeyDown={(e) => e.key === "Enter" && apply()} />
        </label>
        <button className="btn-primary" onClick={apply}>Apply</button>
      </FilterBar>
      {result.state === "loading" && <p className="text-[12.5px] muted">Loading patents…</p>}
      {result.state === "error" && <div className="card-soft p-4 text-[12.5px]">{result.message}</div>}
      {result.state === "loaded" && (
        <div className="flex flex-col gap-4">
          <p className="text-[12.5px] muted">{result.value.total.toLocaleString()} patent(s)</p>
          {result.value.items.map((item) => <PatentCard key={item.id} item={item} />)}
          <div className="flex items-center gap-2">
            <button className="btn-ghost" disabled={offset === 0} onClick={() => page(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
            <button className="btn-ghost" disabled={result.value.items.length < PAGE_SIZE} onClick={() => page(offset + PAGE_SIZE)}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}
