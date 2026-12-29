"use client";

import { useEffect, useMemo, useState } from "react";

import { apiGet } from "@/lib/api-client";
import { countryName } from "@/lib/geo";
import type {
  CountItem,
  MapCountriesResponse,
  MetricsResponse,
  OverviewResponse,
} from "@/lib/types";

/**
 * Global Research Dashboard (mockup rewrite).
 *
 * Every figure is a live read for this page load: corpus counts from
 * GET /api/v1/metrics, rankings and caveats from GET /api/v1/overview, and
 * the regional picture from GET /api/v1/map/countries. A figure the corpus
 * cannot support renders as an em-dash, never an invented zero.
 */

const DASH = "—";

function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return DASH;
  return value.toLocaleString();
}

function IconTile({
  tint,
  stroke,
  children,
  label,
}: {
  tint: string;
  stroke: string;
  children: React.ReactNode;
  label: string;
}) {
  return (
    <span
      role="img"
      aria-label={label}
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl"
      style={{ background: tint, color: stroke }}
    >
      {children}
    </span>
  );
}

function DocIcon() {
  return (
    <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M6 3.5h8L19 8.5V20a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1Z" />
      <path d="M14 3.5V8.5h5" />
      <path d="M8.5 12.5h7M8.5 15.8h7M8.5 19h4.5" />
    </svg>
  );
}

function MineralIcon() {
  return (
    <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M7 3.8h10l4 5.4-9 11L3 9.2l4-5.4Z" />
      <path d="M3 9.2h18M12 20.2 8.6 9.4 12 3.8l3.4 5.6L12 20.2Z" />
    </svg>
  );
}

function OrgIcon() {
  return (
    <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 20.5V8.5L12 4l8 4.5v12" />
      <path d="M4 20.5h16M8 20.5v-5h3.2v5M12.8 20.5v-5H16v5" />
      <path d="M8 11.5h1.6M12.8 11.5H14.4M8 8.6h1.6M12.8 8.6h1.6" />
    </svg>
  );
}

function SourceIcon() {
  return (
    <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx={12} cy={5.6} rx={7.2} ry={2.4} />
      <path d="M4.8 5.6v12.8c0 1.3 3.2 2.4 7.2 2.4s7.2-1.1 7.2-2.4V5.6" />
      <path d="M4.8 12c0 1.3 3.2 2.4 7.2 2.4s7.2-1.1 7.2-2.4" />
    </svg>
  );
}
function KpiCard({
  label,
  value,
  sublabel,
  tint,
  stroke,
  iconLabel,
  icon,
}: {
  label: string;
  value: string;
  sublabel: string;
  tint: string;
  stroke: string;
  iconLabel: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="card flex items-start gap-3 p-5">
      <IconTile tint={tint} stroke={stroke} label={iconLabel}>
        {icon}
      </IconTile>
      <div className="min-w-0">
        <p className="text-[12px] font-semibold muted">{label}</p>
        <p className="mt-1.5 truncate text-[24px] font-extrabold leading-none tabular-nums text-[var(--ink-strong)]">
          {value}
        </p>
        <p className="mt-1.5 line-clamp-2 text-[11.5px] leading-snug muted2">{sublabel}</p>
      </div>
    </div>
  );
}

/** Ring chart for publications by type; no chart library, just dash offsets. */
function TypeDonut({ slices }: { slices: { label: string; count: number }[] }) {
  const total = slices.reduce((sum, slice) => sum + slice.count, 0);
  if (total === 0) {
    return <p className="text-[12.5px] muted">{DASH}</p>;
  }
  const palette = [
    "var(--accent)",
    "var(--accent-strong)",
    "var(--blue)",
    "var(--green)",
    "var(--red)",
    "var(--mut)",
  ];
  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  return (
    <div className="flex flex-wrap items-center gap-6">
      <svg width={150} height={150} viewBox="0 0 150 150" role="img" aria-label="Publications by type">
        <g transform="rotate(-90 75 75)">
          {slices.map((slice, index) => {
            const length = (slice.count / total) * circumference;
            const dash = `${length} ${circumference - length}`;
            const element = (
              <circle
                key={slice.label}
                cx={75}
                cy={75}
                r={radius}
                fill="none"
                stroke={palette[index % palette.length]}
                strokeWidth={22}
                strokeDasharray={dash}
                strokeDashoffset={-offset}
              />
            );
            offset += length;
            return element;
          })}
        </g>
        <text x={75} y={71} textAnchor="middle" fontSize={22} fontWeight={700} fill="var(--ink-strong)">
          {total.toLocaleString()}
        </text>
        <text x={75} y={88} textAnchor="middle" fontSize={10} fill="var(--mut)">
          RECORDS
        </text>
      </svg>
      <ul className="flex min-w-[200px] flex-1 flex-col gap-2">
        {slices.map((slice, index) => (
          <li key={slice.label} className="flex items-center gap-2 text-[12.5px]">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-sm"
              style={{ background: palette[index % palette.length] }}
            />
            <span className="flex-1 truncate">{slice.label}</span>
            <span className="font-semibold tabular-nums">{slice.count.toLocaleString()}</span>
            <span className="w-10 text-right tabular-nums muted2">
              {Math.round((slice.count / total) * 100)}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function MiniBars({ items }: { items: CountItem[] }) {
  if (items.length === 0) {
    return <p className="text-[12.5px] muted">{DASH}</p>;
  }
  const max = Math.max(...items.map((item) => item.count), 1);
  return (
    <ol className="flex flex-col gap-2.5">
      {items.map((item) => (
        <li key={item.key}>
          <div className="flex items-baseline justify-between gap-2 text-[12.5px]">
            <span className="min-w-0 flex-1 truncate">{item.label}</span>
            <span className="font-semibold tabular-nums">{item.count.toLocaleString()}</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full" style={{ background: "var(--line-soft)" }}>
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.max(4, Math.round((item.count / max) * 100))}%`, background: "var(--accent)" }}
            />
          </div>
        </li>
      ))}
    </ol>
  );
}

function RegionBars({ rows }: { rows: { code: string; count: number }[] }) {
  if (rows.length === 0) {
    return <p className="text-[12.5px] muted">{DASH}</p>;
  }
  const max = Math.max(...rows.map((row) => row.count), 1);
  return (
    <ol className="flex flex-col gap-2.5">
      {rows.map((row, index) => (
        <li key={row.code}>
          <div className="flex items-baseline gap-2 text-[12.5px]">
            <span className="w-4 shrink-0 text-[11px] font-bold tabular-nums muted2">{index + 1}</span>
            <span className="min-w-0 flex-1 truncate">{countryName(row.code)}</span>
            <span className="font-semibold tabular-nums">{row.count.toLocaleString()}</span>
          </div>
          <div className="ml-6 mt-1 h-1.5 overflow-hidden rounded-full" style={{ background: "var(--line-soft)" }}>
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.max(4, Math.round((row.count / max) * 100))}%`, background: "var(--blue)" }}
            />
          </div>
        </li>
      ))}
    </ol>
  );
}

function YearBars({ entries }: { entries: { year: number; count: number }[] }) {
  if (entries.length === 0) {
    return <p className="text-[12.5px] muted">{DASH}</p>;
  }
  const sorted = [...entries].sort((a, b) => a.year - b.year);
  const max = Math.max(...sorted.map((entry) => entry.count), 1);
  return (
    <div className="flex h-36 items-end gap-1.5" role="img" aria-label="Records by publication year">
      {sorted.map((entry) => (
        <div key={entry.year} className="flex min-w-0 flex-1 flex-col items-center gap-1.5" title={`${entry.year}: ${entry.count.toLocaleString()}`}>
          <div
            className="w-full rounded-t"
            style={{ height: `${Math.max(6, Math.round((entry.count / max) * 120))}px`, background: "var(--accent)" }}
          />
          <span className="text-[9px] tabular-nums muted2">{String(entry.year).slice(2)}</span>
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [regions, setRegions] = useState<MapCountriesResponse | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setFailure(null);
      const [m, o, r] = await Promise.all([
        apiGet<MetricsResponse>("/api/v1/metrics"),
        apiGet<OverviewResponse>("/api/v1/overview"),
        apiGet<MapCountriesResponse>("/api/v1/map/countries?limit=25"),
      ]);
      if (cancelled) return;
      setMetrics(m.ok ? m.data : null);
      setOverview(o.ok ? o.data : null);
      setRegions(r.ok ? r.data : null);
      setFailure(o.error ?? m.error ?? r.error ?? null);
      setLoading(false);
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const typeSlices = useMemo(() => {
    const byType = metrics?.documents_by_type ?? {};
    return Object.entries(byType)
      .map(([label, count]) => ({ label, count }))
      .sort((a, b) => b.count - a.count);
  }, [metrics]);

  const topMinerals = useMemo(() => (overview?.top_minerals ?? []).slice(0, 7), [overview]);
  const techChips = useMemo(() => overview?.top_technologies ?? [], [overview]);
  const regionRows = useMemo(
    () =>
      (regions?.countries ?? [])
        .slice(0, 6)
        .map((row) => ({ code: row.country_code, count: row.document_count })),
    [regions],
  );
  const yearEntries = useMemo(
    () =>
      Object.entries(metrics?.documents_by_year ?? {}).map(([year, count]) => ({
        year: Number(year),
        count,
      })),
    [metrics],
  );

  const hasAny = metrics !== null || overview !== null || regions !== null;
  const topMineral = overview?.top_minerals?.[0] ?? null;
  const topOrg = overview?.top_organisations?.[0] ?? null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="display-xl">Global Research Dashboard</h1>
      </div>

      {loading && (
        <div className="card-soft flex items-center gap-2 p-4">
          <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--mut2)]" />
          <span className="text-xs font-medium muted">Loading live figures…</span>
        </div>
      )}

      {!loading && failure && !hasAny && (
        <div className="card-soft border-[var(--red)] bg-[var(--red-soft)] p-4">
          <p className="text-xs font-semibold" style={{ color: "var(--red)" }}>
            Could not load dashboard data
          </p>
          <p className="mt-1 text-[12.5px] leading-relaxed muted">{failure}</p>
        </div>
      )}

      {!loading && hasAny && (
        <div className="flex flex-col gap-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Total Publications"
              value={metrics ? formatCount(metrics.documents_total) : DASH}
              sublabel="Indexed documents in corpus"
              tint="var(--accent-soft)"
              stroke="var(--accent-strong)"
              iconLabel="Publications icon"
              icon={<DocIcon />}
            />
            <KpiCard
              label="Top Mineral"
              value={topMineral ? topMineral.label : DASH}
              sublabel={topMineral ? `${formatCount(topMineral.count)} linked documents` : "No mineral mentions extracted yet"}
              tint="var(--accent-soft)"
              stroke="var(--accent-strong)"
              iconLabel="Mineral icon"
              icon={<MineralIcon />}
            />
            <KpiCard
              label="Top Organisation"
              value={topOrg ? topOrg.label : DASH}
              sublabel={topOrg ? `${formatCount(topOrg.count)} linked documents` : "No organisation mentions extracted yet"}
              tint="var(--accent-soft)"
              stroke="var(--accent-strong)"
              iconLabel="Organisation icon"
              icon={<OrgIcon />}
            />
            <KpiCard
              label="Active Sources"
              value={metrics ? formatCount(metrics.sources_active) : DASH}
              sublabel={metrics ? `${formatCount(metrics.jobs_total)} ingestion runs recorded` : "Source counts unavailable"}
              tint="var(--accent-soft)"
              stroke="var(--accent-strong)"
              iconLabel="Sources icon"
              icon={<SourceIcon />}
            />
          </div>
          <div className="grid gap-5 lg:grid-cols-3">
            <section className="card p-5">
              <h2 className="section-label">Publications by Type</h2>
              <div className="mt-4"><TypeDonut slices={typeSlices} /></div>
            </section>
            <section className="card p-5">
              <h2 className="section-label">Regional Activity</h2>
              <p className="mb-3 text-[11.5px] muted2">Top countries by linked documents</p>
              <RegionBars rows={regionRows} />
            </section>
            <section className="card p-5">
              <h2 className="section-label">Top Minerals</h2>
              <div className="mt-3"><MiniBars items={topMinerals} /></div>
            </section>
          </div>
          <div className="grid gap-5 lg:grid-cols-3">
            <section className="card p-5 lg:col-span-2">
              <h2 className="section-label">Records by Year</h2>
              <div className="mt-4"><YearBars entries={yearEntries} /></div>
              <p className="mt-3 text-[11.5px] muted2">Publication-year coverage; undated records are excluded from this chart.</p>
            </section>
            <section className="card p-5">
              <h2 className="section-label">Key Research Areas</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {techChips.length === 0 ? <span className="text-[12.5px] muted">{DASH}</span> : techChips.slice(0, 10).map((t) => (
                  <span key={t.key} className="pill pill-blue">{t.label}</span>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}

