"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { FilterBar, FilterSelect } from "@/components/common";
import { apiGet } from "@/lib/api-client";
import type { CatalogPage, CatalogRow } from "@/lib/types";

const PAGE_SIZE = 25;

const SORTS = [
  { key: "records_desc", label: "Most records" },
  { key: "mentions_desc", label: "Most mentions" },
  { key: "name_asc", label: "Name A-Z" },
  { key: "name_desc", label: "Name Z-A" },
];

type State =
  | { state: "loading" }
  | { state: "loaded"; value: CatalogPage }
  | { state: "error"; message: string };

function TechnologyCard({ row }: { row: CatalogRow }) {
  const years =
    row.first_year || row.last_year
      ? `${row.first_year ?? "—"}–${row.last_year ?? "—"}`
      : "—";
  return (
    <Link
      href={`/search?q=${encodeURIComponent(row.name)}`}
      className="card block p-5 transition hover:-translate-y-0.5"
    >
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-[15px] font-bold">{row.name}</h3>
        <span className="ml-auto text-[12px] font-semibold tabular-nums">
          {row.record_count.toLocaleString()} record{row.record_count === 1 ? "" : "s"}
        </span>
      </div>
      <p className="mt-1.5 text-[12.5px] muted">
        {row.mention_count.toLocaleString()} mention{row.mention_count === 1 ? "" : "s"} · {years}
      </p>
      {row.aliases.length > 0 && (
        <p className="mt-1 text-[11.5px] muted2">Also: {row.aliases.slice(0, 5).join(", ")}</p>
      )}
    </Link>
  );
}

export default function TechnologiesPage() {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("records_desc");
  const [offset, setOffset] = useState(0);
  const [result, setResult] = useState<State>({ state: "loading" });

  const run = useCallback(async (params: { q: string; sort: string; offset: number }) => {
    setResult({ state: "loading" });
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    search.set("sort", params.sort);
    search.set("limit", String(PAGE_SIZE));
    search.set("offset", String(params.offset));
    const response = await apiGet<CatalogPage>(`/api/v1/technologies?${search.toString()}`);
    if (response.ok && response.data) setResult({ state: "loaded", value: response.data });
    else setResult({ state: "error", message: response.error ?? "Technologies failed to load" });
  }, []);

  useEffect(() => {
    void run({ q: "", sort: "records_desc", offset: 0 });
  }, [run]);

  const apply = () => {
    setOffset(0);
    void run({ q, sort, offset: 0 });
  };
  const page = (next: number) => {
    setOffset(next);
    void run({ q, sort, offset: next });
  };

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="display-xl">Technologies</h1>
        <p className="mt-1.5 text-[13px] muted">
          Technology entities from the indexed corpus, with measured record and mention counts.
        </p>
      </div>
      <FilterBar>
        <label className="flex min-w-0 flex-[2] flex-col gap-1.5" style={{ minWidth: 200 }}>
          <span className="text-[11px] font-semibold muted">Name search</span>
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="battery…" onKeyDown={(e) => e.key === "Enter" && apply()} />
        </label>
        <FilterSelect label="Sort" value={sort} onChange={setSort} placeholder="Most records" options={SORTS} />
        <button className="btn-primary" onClick={apply}>Apply</button>
      </FilterBar>
      {result.state === "loading" && <p className="text-[12.5px] muted">Loading technologies…</p>}
      {result.state === "error" && <div className="card-soft p-4 text-[12.5px]">{result.message}</div>}
      {result.state === "loaded" && (
        <div className="flex flex-col gap-4">
          <p className="text-[12.5px] muted">{result.value.total.toLocaleString()} technolog(ies)</p>
          {result.value.items.map((row) => <TechnologyCard key={row.id} row={row} />)}
          <div className="flex items-center gap-2">
            <button className="btn-ghost" disabled={offset === 0} onClick={() => page(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
            <button className="btn-ghost" disabled={result.value.items.length < PAGE_SIZE} onClick={() => page(offset + PAGE_SIZE)}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}
