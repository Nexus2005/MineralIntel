"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import type { CountItem, CoverageNote, Kpi, RecordCard } from "@/lib/types";

/**
 * Shared presentation primitives for the analysis surfaces.
 *
 * Two rules are encoded here rather than repeated in every page:
 *
 * - a figure the corpus cannot support renders as "Not available" instead of a
 *   zero that reads like a measured fact;
 * - a stated limitation (a `CoverageNote`) is always rendered verbatim, so the
 *   caveat travels with the number it qualifies.
 */

export type Loadable<T> =
  | { state: "loading" }
  | { state: "loaded"; value: T }
  | { state: "error"; message: string };

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="card-soft flex items-center gap-2 p-4">
      <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--mut2)]" />
      <span className="text-xs font-medium muted">{label}</span>
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="card-soft border-[var(--red)] bg-[var(--red-soft)] p-4">
      <p className="text-xs font-semibold" style={{ color: "var(--red)" }}>
        Could not load this data
      </p>
      <p className="mt-1 text-[12.5px] leading-relaxed muted">{message}</p>
      <p className="mt-1 text-[11.5px] muted2">
        The backend reports database problems in the response body, so the text
        above is the server&apos;s own message.
      </p>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  lead,
  actions,
}: {
  eyebrow: string;
  title: string;
  lead: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <h1 className="display-xl">{title}</h1>
        <p className="mt-1.5 max-w-3xl text-[13px] leading-relaxed muted">{lead}</p>
        <span className="sr-only">{eyebrow}</span>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function KpiRow({ kpis }: { kpis: Kpi[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {kpis.map((kpi) => (
        <div key={kpi.key} className="card p-5">
          <p className="text-[12px] font-semibold muted">{kpi.label}</p>
          <p className="mt-3 text-[24px] font-extrabold leading-none text-[var(--ink-strong)]">
            {kpi.available ? kpi.value.toLocaleString() : "—"}
          </p>
          {kpi.sublabel && (
            <p className="mt-1.5 text-[11.5px] leading-snug muted2">{kpi.sublabel}</p>
          )}
          {kpi.href && kpi.available && (
            <Link
              href={kpi.href}
              className="mt-2 inline-block text-[11.5px] font-semibold"
              style={{ color: "var(--blue)" }}
            >
              View records →
            </Link>
          )}
        </div>
      ))}
    </div>
  );
}

export function BarList({
  items,
  emptyLabel = "Nothing to show for this scope yet.",
}: {
  items: CountItem[];
  emptyLabel?: string;
}) {
  if (items.length === 0) {
    return <p className="text-[12.5px] muted">{emptyLabel}</p>;
  }
  const max = Math.max(...items.map((item) => item.count), 1);
  return (
    <ul className="flex flex-col gap-2.5">
      {items.map((item) => (
        <li key={item.key} className="flex items-center gap-3">
          <span className="w-[38%] truncate text-[12.5px] font-medium" title={item.label}>
            {item.label}
          </span>
          <span className="h-2 flex-1 overflow-hidden rounded-full bg-[var(--line-soft)]">
            <span
              className="block h-full rounded-full"
              style={{
                width: `${Math.max(2, (item.count / max) * 100)}%`,
                background:
                  "linear-gradient(90deg, var(--accent-strong) 0%, var(--accent) 100%)",
              }}
            />
          </span>
          <span className="w-12 text-right text-[12px] font-semibold tabular-nums">
            {item.count.toLocaleString()}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function Notes({ notes }: { notes: CoverageNote[] }) {
  if (notes.length === 0) return null;
  return (
    <div className="card-soft border-[var(--amber)] bg-[var(--accent-soft)] p-4">
      <p
        className="text-[11px] font-semibold uppercase tracking-wider"
        style={{ color: "var(--amber)" }}
      >
        What these numbers do not say
      </p>
      <ul className="mt-2 flex flex-col gap-1.5">
        {notes.map((note) => (
          <li key={note.code} className="text-[12.5px] leading-relaxed muted">
            {note.message}
            {note.affected > 0 && (
              <span className="ml-1 font-semibold">
                ({note.affected.toLocaleString()} rows)
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function NoteLines({ notes }: { notes: string[] }) {
  if (notes.length === 0) return null;
  return (
    <ul className="flex flex-col gap-1.5">
      {notes.map((note) => (
        <li key={note} className="text-[11.5px] leading-relaxed muted2">
          • {note}
        </li>
      ))}
    </ul>
  );
}

export function RecordRow({ record }: { record: RecordCard }) {
  const year = record.publication_date?.slice(0, 4) ?? "no date";
  return (
    <Link
      href={`/documents/${record.id}`}
      className="card-soft block p-4 transition hover:-translate-y-0.5"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="pill pill-blue">{record.document_type}</span>
        <span className="pill pill-gray">{record.source.name}</span>
        <span className="ml-auto text-[11px] font-semibold muted2">{year}</span>
      </div>
      <h3 className="mt-2.5 text-[14px] font-bold leading-snug">{record.title}</h3>
      {record.abstract && (
        <p className="mt-1.5 line-clamp-2 text-[12.5px] leading-relaxed muted">
          {record.abstract}
        </p>
      )}
    </Link>
  );
}

/** Filter rail shared by pages with the mockup's labelled selects. */
export function FilterBar({ children }: { children: ReactNode }) {
  return (
    <div className="card flex flex-wrap items-end gap-3 p-4">{children}</div>
  );
}

export function FilterSelect({
  label,
  value,
  onChange,
  options,
  placeholder,
  minWidth,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { key: string; label: string }[];
  placeholder: string;
  minWidth?: number;
}) {
  return (
    <label
      className="flex min-w-0 flex-1 flex-col gap-1.5"
      style={{ minWidth: minWidth ?? 150 }}
    >
      <span className="text-[11px] font-semibold muted">{label}</span>
      <select
        className="input"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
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

export function Section({
  title,
  hint,
  children,
}: {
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
