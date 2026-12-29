"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { BubbleLegend, WorldMap } from "@/components/WorldMap";
import { ErrorBox, Loading, NoteLines } from "@/components/common";
import { apiGet } from "@/lib/api-client";
import { countryName, shapelessCodes } from "@/lib/geo";
import type { FacetsResponse, MapCountriesResponse } from "@/lib/types";

/**
 * Global Activity Map.
 *
 * What a bubble is: the number of in-scope records whose authors listed an
 * affiliation in that country, as recorded upstream. What it is not: a claim
 * about mineral deposits, projects or demand. The page states both, because a
 * map invites exactly the wrong reading unless it says otherwise.
 */

interface Filters {
  mineral_id: string;
  document_type: string;
  year_from: string;
  year_to: string;
}

const NO_FILTERS: Filters = {
  mineral_id: "",
  document_type: "",
  year_from: "",
  year_to: "",
};

function buildQuery(filters: Filters): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) search.set(key, value);
  }
  return search.toString();
}

function Select({
  label,
  value,
  onChange,
  options,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { key: string; label: string }[];
  placeholder: string;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
        {label}
      </span>
      <select className="input" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option key={option.key} value={option.key}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

function YearFilter({
  label,
  value,
  placeholder,
  onChange,
}: {
  label: string;
  value: string;
  placeholder: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[11px] font-semibold uppercase tracking-wider muted2">
        {label}
      </span>
      <input
        className="input"
        inputMode="numeric"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value.replace(/[^0-9]/g, "").slice(0, 4))}
      />
    </label>
  );
}

export default function GlobalActivityMapPage() {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [selected, setSelected] = useState<string | null>(null);
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [result, setResult] = useState<
    | { state: "loading" }
    | { state: "loaded"; value: MapCountriesResponse }
    | { state: "error"; message: string }
  >({ state: "loading" });

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const response = await apiGet<FacetsResponse>("/api/v1/facets");
      if (!cancelled && response.ok && response.data) setFacets(response.data);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const load = useCallback(async (current: Filters) => {
    setResult({ state: "loading" });
    const query = buildQuery(current);
    const path = query ? `/api/v1/map/countries?${query}` : "/api/v1/map/countries";
    const response = await apiGet<MapCountriesResponse>(path);
    setResult(
      response.ok && response.data
        ? { state: "loaded", value: response.data }
        : { state: "error", message: response.error ?? "unknown error" },
    );
  }, []);

  useEffect(() => {
    void load(filters);
  }, [filters, load]);

  const countries = result.state === "loaded" ? result.value.countries : [];
  const maxCount = useMemo(
    () => countries.reduce((max, row) => Math.max(max, row.document_count), 0),
    [countries],
  );
  const undrawable = useMemo(() => {
    const codes = shapelessCodes(countries.map((row) => row.country_code));
    return codes.map((code) => ({
      code,
      name: countryName(code),
      count: countries.find((row) => row.country_code === code)?.document_count ?? 0,
    }));
  }, [countries]);

  function update<K extends keyof Filters>(key: K, value: Filters[K]) {
    setSelected(null);
    setFilters((previous) => ({ ...previous, [key]: value }));
  }

  const activeFilters = Object.values(filters).filter(Boolean).length;

  return (
    <div>
      <header className="mb-6">
        <span className="section-label">Geographic view</span>
        <h1 className="display-xl mt-3">Global Activity Map</h1>
        <p className="mt-2 max-w-3xl text-[13.5px] leading-relaxed muted">
          Where the research activity in this corpus sits, by author affiliation.
          Nothing here is a deposit, a project or a demand figure.
        </p>
      </header>

      <div className="grid gap-5 lg:grid-cols-[220px_minmax(0,1fr)_250px]">
        <aside className="card flex h-fit flex-col gap-4 p-4">
          <div className="flex items-baseline justify-between">
            <h2 className="section-label">Filters</h2>
            {activeFilters > 0 && (
              <button
                type="button"
                className="text-[11px] font-semibold underline muted"
                onClick={() => {
                  setSelected(null);
                  setFilters(NO_FILTERS);
                }}
              >
                Reset
              </button>
            )}
          </div>

          <Select
            label="Mineral"
            value={filters.mineral_id}
            placeholder="All minerals"
            onChange={(value) => update("mineral_id", value)}
            options={(facets?.minerals ?? []).map((item) => ({
              key: item.id,
              label: item.name,
            }))}
          />

          <Select
            label="Record type"
            value={filters.document_type}
            placeholder="All types"
            onChange={(value) => update("document_type", value)}
            options={(facets?.document_types ?? []).map((item) => ({
              key: item.key,
              label: item.label,
            }))}
          />

          <div className="grid grid-cols-2 gap-2">
            <YearFilter
              label="From"
              value={filters.year_from}
              placeholder="1900"
              onChange={(value) => update("year_from", value)}
            />
            <YearFilter
              label="To"
              value={filters.year_to}
              placeholder="2100"
              onChange={(value) => update("year_to", value)}
            />
          </div>

          <div className="border-t pt-3" style={{ borderColor: "var(--line-soft)" }}>
            <p className="text-[11.5px] leading-relaxed muted2">
              Filters are applied in the database for this request only. Nothing is
              precomputed or cached, so the map always matches the filters beside
              it.
            </p>
          </div>
        </aside>


        <section className="canvas flex flex-col gap-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="section-label">Regional activity</span>
            <span className="text-[11.5px] muted2">
              {result.state === "loaded"
                ? `${result.value.documents_with_country.toLocaleString()} of ${result.value.total_documents.toLocaleString()} record(s) in scope list an author country`
                : "author affiliation, as recorded upstream"}
            </span>
          </div>

          {result.state === "loading" && <Loading label="Reading country counts…" />}
          {result.state === "error" && <ErrorBox message={result.message} />}

          {result.state === "loaded" && countries.length === 0 && (
            <p className="text-[13px] leading-relaxed muted">
              No record in this scope carries an author country, so the map stays
              unlit. That is an empty scope, not an absence of activity — widen the
              filters or ingest more records.
            </p>
          )}

          {/* The base map is drawn even while counts load, so the geography is
              never hidden behind a spinner. */}
          <WorldMap
            data={countries}
            selected={selected}
            onSelect={(iso2) =>
              setSelected((previous) => (previous === iso2 ? null : iso2))
            }
          />

          {result.state === "loaded" && countries.length > 0 && (
            <div
              className="flex flex-wrap items-end justify-between gap-4 border-t pt-4"
              style={{ borderColor: "var(--line-soft)" }}
            >
              <BubbleLegend maxCount={maxCount} />
              <NoteLines notes={result.value.notes} />
            </div>
          )}

          {undrawable.length > 0 && (
            <p className="text-[11.5px] leading-relaxed muted2">
              {undrawable.length} country code(s) in this scope have no shape at the
              1:110m scale and are listed in the panel instead:{" "}
              {undrawable.map((item) => item.name).join(", ")}.
            </p>
          )}
        </section>


        <aside className="card flex h-fit flex-col gap-4 p-4">
          <h2 className="section-label">Top countries</h2>

          {result.state === "loaded" && countries.length > 0 ? (
            <ol className="flex flex-col gap-3">
              {countries.slice(0, 12).map((row, index) => (
                <li key={row.country_code}>
                  <button
                    type="button"
                    className="flex w-full items-center gap-2 text-left"
                    onClick={() =>
                      setSelected((previous) =>
                        previous === row.country_code ? null : row.country_code,
                      )
                    }
                  >
                    <span className="w-4 text-[11px] font-bold tabular-nums muted2">
                      {index + 1}
                    </span>
                    <span
                      className={`flex-1 truncate text-[12.5px] ${
                        selected === row.country_code ? "font-bold" : "font-medium"
                      }`}
                    >
                      {countryName(row.country_code)}
                    </span>
                    <span className="text-[12px] font-semibold tabular-nums">
                      {row.document_count}
                    </span>
                  </button>
                  <span
                    className="mt-1.5 block h-1.5 overflow-hidden rounded-full"
                    style={{ background: "var(--line-soft)" }}
                  >
                    <span
                      className="block h-full rounded-full"
                      style={{
                        width: `${Math.max(3, (row.document_count / Math.max(maxCount, 1)) * 100)}%`,
                        background:
                          "linear-gradient(90deg, var(--accent-strong) 0%, var(--accent) 100%)",
                      }}
                    />
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-[12px] muted">No country activity in this scope.</p>
          )}

          {undrawable.length > 0 && (
            <div className="border-t pt-3" style={{ borderColor: "var(--line-soft)" }}>
              <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
                Has records, no map shape
              </p>
              <ul className="mt-2 flex flex-col gap-1">
                {undrawable.map((item) => (
                  <li key={item.code} className="flex justify-between text-[12px] muted">
                    <span>{item.name}</span>
                    <span className="font-semibold tabular-nums">{item.count}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="border-t pt-3" style={{ borderColor: "var(--line-soft)" }}>
            <p className="text-[11.5px] leading-relaxed muted2">
              A country with no bubble may simply have no records in this scope; it
              is never drawn as a measured zero. Counts overlap, because one record
              can list authors in several countries.
            </p>
          </div>
        </aside>

      </div>
    </div>
  );
}

