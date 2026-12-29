"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  BarList,
  ErrorBox,
  FilterBar,
  FilterSelect,
  Loading,
  NoteLines,
  PageHeader,
  Section,
  type Loadable,
} from "@/components/common";
import TrendLines, { seriesColour as seriesColourFn } from "@/components/TrendLines";
import { apiGet } from "@/lib/api-client";
import type {
  CountItem,
  FacetsResponse,
  OverviewResponse,
  TrendsResponse,
} from "@/lib/types";

/**
 * Research Trends & Outlook.
 * Live reads only: counts from GET /api/v1/trends, rankings from
 * GET /api/v1/overview. Unavailable renders as an em-dash.
 */

const DASH = "—";

/**
 * Trends & Analysis.
 *
 * Every chart states its own scope: the response echoes the filters and the
 * observed year range, and the caption at the bottom is rendered from that echo
 * rather than from the form state, so a chart can never be captioned with
 * filters it did not actually use.
 */

const GROUP_BY = [
  { key: "document_type", label: "Record type" },
  { key: "source", label: "Source" },
  { key: "mineral", label: "Mineral" },
  { key: "technology", label: "Technology" },
  { key: "organisation", label: "Organisation" },
];

function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return DASH;
  return value.toLocaleString();
}

function Card({ title, hint, children }: {
  title: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="card p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="section-label">{title}</h2>
        {hint && <span className="text-[11.5px] muted2">{hint}</span>}
      </div>
      {children}
    </section>
  );
}

function ChartIcon() {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 4v15.5h16" />
      <path d="M7 14.5 10.5 10l3 3 4.5-6.5" />
    </svg>
  );
}

function BarsIcon() {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 20h16" />
      <path d="M7 20v-7M12 20V6.5M17 20v-10" />
    </svg>
  );
}

function MineralIcon() {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M7 3.8h10l4 5.4-9 11L3 9.2l4-5.4Z" />
      <path d="M3 9.2h18M12 20.2 8.6 9.4 12 3.8l3.4 5.6L12 20.2Z" />
    </svg>
  );
}

function TechIcon() {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <circle cx={12} cy={12} r={2.6} />
      <path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5l-2.1 2.1M7.6 16.4l-2.1 2.1" />
    </svg>
  );
}

function OutlookIcon() {
  return (
    <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <circle cx={12} cy={12} r={8.2} />
      <path d="M12 7.5V12l3 2" />
    </svg>
  );
}

type Filters = {
  mineral_id: string;
  technology_id: string;
  organisation_id: string;
  document_type: string;
  source: string;
  year_from: string;
  year_to: string;
  group_by: string;
};

const EMPTY: Filters = {
  mineral_id: "",
  technology_id: "",
  organisation_id: "",
  document_type: "",
  source: "",
  year_from: "",
  year_to: "",
  group_by: "document_type",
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

function TextFilter({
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
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}


export default function TrendsPage() {
  const [filters, setFilters] = useState<Filters>(EMPTY);
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [result, setResult] = useState<Loadable<TrendsResponse>>({ state: "loading" });
  const [overview, setOverview] = useState<OverviewResponse | null>(null);

  useEffect(() => {
    void (async () => {
      const response = await apiGet<FacetsResponse>("/api/v1/facets");
      if (response.ok && response.data) setFacets(response.data);
    })();
    void (async () => {
      const response = await apiGet<OverviewResponse>("/api/v1/overview");
      if (response.ok && response.data) setOverview(response.data);
    })();
  }, []);

  const run = useCallback(async (applied: Filters) => {
    setResult({ state: "loading" });
    const query = buildQuery(applied);
    const response = await apiGet<TrendsResponse>(
      query ? `/api/v1/trends?${query}` : "/api/v1/trends",
    );
    if (response.ok && response.data) {
      setResult({ state: "loaded", value: response.data });
    } else {
      setResult({ state: "error", message: response.error ?? "the backend returned no body" });
    }
  }, []);

  useEffect(() => {
    void run(EMPTY);
  }, [run]);

  const set = (patch: Partial<Filters>) => setFilters({ ...filters, ...patch });

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Trends & Analysis"
        title="Research Trends"
        lead="Year-by-year record counts from the indexed corpus, split by one grouping dimension. Counts of indexed records — not national statistics — and every chart repeats the scope it used."
      />

      <FilterBar>
        <FilterSelect
          label="Mineral"
          value={filters.mineral_id}
          placeholder="Any mineral"
          onChange={(value) => set({ mineral_id: value })}
          options={(facets?.minerals ?? []).map((item) => ({ key: item.id, label: item.name }))}
        />
        <FilterSelect
          label="Technology"
          value={filters.technology_id}
          placeholder="Any technology"
          onChange={(value) => set({ technology_id: value })}
          options={(facets?.technologies ?? []).map((item) => ({ key: item.id, label: item.name }))}
        />
        <FilterSelect
          label="Organisation"
          value={filters.organisation_id}
          placeholder="Any organisation"
          onChange={(value) => set({ organisation_id: value })}
          options={(facets?.organisations ?? []).map((item) => ({ key: item.id, label: item.name }))}
        />
        <FilterSelect
          label="Record type"
          value={filters.document_type}
          placeholder="All record types"
          onChange={(value) => set({ document_type: value })}
          options={(facets?.document_types ?? []).map((item) => ({
            key: item.key,
            label: `${item.label} (${item.count.toLocaleString()})`,
          }))}
        />
        <FilterSelect
          label="Source"
          value={filters.source}
          placeholder="All connected sources"
          onChange={(value) => set({ source: value })}
          options={(facets?.sources ?? []).map((item) => ({
            key: item.key,
            label: `${item.label} (${item.count})`,
          }))}
        />
        <FilterSelect
          label="Group by"
          value={filters.group_by}
          placeholder="Record type"
          onChange={(value) => set({ group_by: value || "document_type" })}
          options={GROUP_BY}
        />
        <label className="flex min-w-0 flex-1 flex-col gap-1.5" style={{ minWidth: 110 }}>
          <span className="text-[11px] font-semibold muted">Year from</span>
          <input className="input" inputMode="numeric" placeholder="e.g. 2015"
            value={filters.year_from} onChange={(e) => set({ year_from: e.target.value })} />
        </label>
        <label className="flex min-w-0 flex-1 flex-col gap-1.5" style={{ minWidth: 110 }}>
          <span className="text-[11px] font-semibold muted">Year to</span>
          <input className="input" inputMode="numeric" placeholder="e.g. 2025"
            value={filters.year_to} onChange={(e) => set({ year_to: e.target.value })} />
        </label>
        <button className="btn-primary" onClick={() => void run(filters)}>Apply scope</button>
        <button className="btn-ghost" onClick={() => { setFilters(EMPTY); void run(EMPTY); }}>Reset</button>
      </FilterBar>

      {result.state === "loading" && <Loading label="Computing trends..." />}
      {result.state === "error" && <ErrorBox message={result.message} />}

      {result.state === "loaded" && <TrendsView value={result.value} />}
    </div>
  );
}

function TrendsView({ value }: { value: TrendsResponse }) {
  const peak = Math.max(...value.observed_year_totals.map((point) => point.count), 1);
  const datedSeries = value.series.filter((line) => line.points.length > 0);
  const lineMin = Math.min(
    ...datedSeries.flatMap((line) => line.points.map((point) => point.year)),
  );
  const lineMax = Math.max(
    ...datedSeries.flatMap((line) => line.points.map((point) => point.year)),
  );
  const totalNow = datedSeries.reduce((sum, line) => {
    const latest = line.points.find((point) => point.year === lineMax);
    return sum + (latest?.count ?? 0);
  }, 0);
  return (
    <>
      <Section
        title="Activity by year"
        hint={
          value.range.year_from
            ? `Observed range ${value.range.year_from}-${value.range.year_to}`
            : "No dated record in this scope"
        }
      >
        {value.series.length === 0 ? (
          <p className="text-[12.5px] muted">
            No records match this scope, so there is nothing to plot. Adapt the filters
            above and re-run.
          </p>
        ) : (
          <div className="flex flex-col gap-5">
            <ul className="flex flex-wrap gap-3">
              {value.series.map((series, index) => (
                <li key={series.key} className="flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ background: seriesColourFn(index % 6) }}
                  />
                  <span className="text-[12px] font-medium">{series.label}</span>
                  <span className="text-[11.5px] muted2">
                    {series.total.toLocaleString()} records
                  </span>
                </li>
              ))}
            </ul>

            {datedSeries.length > 0 && (
              <TrendLines series={datedSeries} minYear={lineMin} maxYear={lineMax} />
            )}

            <p className="text-[12px] leading-relaxed muted">
              {lineMin === lineMax
                ? `Every dated record in this scope sits in ${lineMax}, so the series have no slope to show yet. The moment a second year enters the corpus, lines appear.`
                : `Most recent year in scope: ${lineMax}, carrying ${totalNow.toLocaleString()} of the ${value.total_records.toLocaleString()} matching records dated to it.`}
            </p>

            {value.observed_year_totals.length > 0 && (
              <div className="flex items-end gap-1.5 overflow-x-auto pb-2">
                {value.observed_year_totals.map((point) => (
                  <div
                    key={point.year}
                    className="flex shrink-0 flex-col items-center gap-1"
                    style={{ width: 34 }}
                  >
                    <span className="text-[10.5px] font-semibold tabular-nums muted2">
                      {point.count}
                    </span>
                    <span
                      className="w-full rounded-t-md"
                      style={{
                        height: Math.max(4, (point.count / peak) * 120),
                        background:
                          "linear-gradient(180deg, var(--blue) 0%, var(--sky-soft) 100%)",
                      }}
                    />
                    <span className="text-[10px] muted2">{point.year}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Section>

      <Section
        title="Series detail"
        hint="Points sum to the dated total, which can sit below the full total"
      >
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[12.5px]">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider muted2">
                <th className="border-b border-[var(--line-soft)] py-2 pr-3">Series</th>
                <th className="border-b border-[var(--line-soft)] py-2 pr-3 text-right">Records</th>
                <th className="border-b border-[var(--line-soft)] py-2 pr-3 text-right">Dated</th>
                <th className="border-b border-[var(--line-soft)] py-2 pr-3">First year</th>
                <th className="border-b border-[var(--line-soft)] py-2">Last year</th>
              </tr>
            </thead>
            <tbody>
              {value.series.map((series) => (
                <tr key={series.key}>
                  <td className="border-b border-[var(--line-soft)] py-2 pr-3 font-medium">
                    {series.label}
                  </td>
                  <td className="border-b border-[var(--line-soft)] py-2 pr-3 text-right tabular-nums">
                    {series.total.toLocaleString()}
                  </td>
                  <td className="border-b border-[var(--line-soft)] py-2 pr-3 text-right tabular-nums">
                    {series.dated_total.toLocaleString()}
                  </td>
                  <td className="border-b border-[var(--line-soft)] py-2 pr-3 tabular-nums">
                    {series.points[0]?.year ?? "-"}
                  </td>
                  <td className="border-b border-[var(--line-soft)] py-2 tabular-nums">
                    {series.points[series.points.length - 1]?.year ?? "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      {value.distribution.length > 0 && (
        <Section title="Share by group" hint="All in-scope records, before the year split">
          <BarList items={value.distribution} />
        </Section>
      )}

      <div className="card-soft p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider muted2">
          Scope of the figures above
        </p>
        <p className="mt-1.5 text-[12px] leading-relaxed muted">
          Grouping: {value.filters.group_by}
          {value.filters.document_type ? ` / type ${value.filters.document_type}` : ""}
          {value.filters.source ? ` / source ${value.filters.source}` : ""}
          {value.filters.year_from ? ` / from ${value.filters.year_from}` : ""}
          {value.filters.year_to ? ` / to ${value.filters.year_to}` : ""} /{" "}
          {value.total_records.toLocaleString()} matching records,{" "}
          {value.total_without_year.toLocaleString()} without a publication date.
        </p>
        <div className="mt-2">
          <NoteLines notes={value.notes} />
        </div>
      </div>
    </>
  );
}
