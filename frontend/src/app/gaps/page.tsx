"use client";

import { useEffect, useState } from "react";

import {
  ErrorBox,
  KpiRow,
  Loading,
  NoteLines,
  PageHeader,
  RecordRow,
  Section,
  type Loadable,
} from "@/components/common";
import { apiGet } from "@/lib/api-client";
import type { GapOverviewResponse, HeatmapCell } from "@/lib/types";

/**
 * Gap & Overlap.
 *
 * The page renders the backend's own framing: a gap candidate says the corpus is
 * "thin", never that "no research exists"; an overlap pair shows the method and
 * component scores that produced it, because a similarity score is a signal to
 * review, not a verdict.
 */

const SHADE = [
  "var(--heat-0)",
  "var(--heat-1)",
  "var(--heat-2)",
  "var(--heat-3)",
  "var(--heat-4)",
  "var(--heat-5)",
];

export default function GapsPage() {
  const [result, setResult] = useState<Loadable<GapOverviewResponse>>({
    state: "loading",
  });

  useEffect(() => {
    void (async () => {
      const response = await apiGet<GapOverviewResponse>("/api/v1/gaps");
      if (response.ok && response.data) {
        setResult({ state: "loaded", value: response.data });
      } else {
        setResult({ state: "error", message: response.error ?? "the backend returned no body" });
      }
    })();
  }, []);

  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        eyebrow="Gap & Overlap"
        title="Where the corpus is thin, and where it doubles up"
        lead="Both surfaces are computed from the indexed records on request. A gap is a statement about this corpus, not about the world; an overlap is a ranked similarity to review, not a duplicate verdict."
      />

      {result.state === "loading" && <Loading label="Scanning coverage..." />}
      {result.state === "error" && <ErrorBox message={result.message} />}

      {result.state === "loaded" && <GapsView value={result.value} />}
    </div>
  );
}

function HeatCell({ cell, maxValue }: { cell: HeatmapCell; maxValue: number }) {
  const intensity =
    cell.value === 0 ? 0 : Math.min(5, Math.ceil((cell.value / maxValue) * 5));
  return (
    <td className="p-1">
      <div
        className="flex h-11 w-16 flex-col items-center justify-center rounded-md text-[11px] font-semibold"
        style={{
          background: SHADE[intensity],
          color: intensity >= 4 ? "var(--accent-ink)" : undefined,
        }}
        title={
          `${cell.value} records — row total ${cell.row_total}, column total ${cell.column_total}` +
          (cell.sparse ? " (sparse)" : "")
        }
      >
        {cell.value}
        {cell.sparse && <span className="text-[9px] font-normal">sparse</span>}
      </div>
    </td>
  );
}

function GapsView({ value }: { value: GapOverviewResponse }) {
  const heat = value.heatmap;
  return (
    <>
      <KpiRow kpis={value.kpis} />

      <Section
        title="Coverage heatmap"
        hint={`${heat.row_label} × ${heat.column_label} — each cell against its own row and column totals`}
      >
        <div className="overflow-x-auto">
          <table className="border-collapse text-[11.5px]">
            <thead>
              <tr>
                <th className="p-1.5 text-left font-semibold muted2">{heat.row_label}</th>
                {heat.columns.map((column) => (
                  <th key={column} className="p-1.5 text-center font-semibold muted2">
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {heat.rows.map((row) => (
                <tr key={row}>
                  <td className="p-1.5 pr-3 font-medium">{row}</td>
                  {heat.columns.map((column) => {
                    const cell = heat.cells.find(
                      (item) => item.row === row && item.column === column,
                    );
                    if (!cell) return <td key={column} className="p-1" />;
                    return <HeatCell key={column} cell={cell} maxValue={heat.max_value} />;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="mt-3 flex flex-wrap gap-3">
          {heat.scale.map((step) => (
            <li key={step.label} className="text-[11px] muted2">
              {step.label}: {step.detail}
            </li>
          ))}
        </ul>
      </Section>

      <Section
        title="Sparse combinations"
        hint={`Under ${value.sparse_threshold} record(s) — thin in this corpus, not absent from the world`}
      >
        <ul className="flex flex-col gap-2.5">
          {value.top_gaps.length === 0 && (
            <li className="text-[12.5px] muted">
              No sparse combination stands out at this threshold.
            </li>
          )}
          {value.top_gaps.map((gap) => (
            <li key={gap.id} className="card-soft p-4">
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="text-[13.5px] font-bold">
                  {gap.mineral_name ?? "Any mineral"}
                </span>
                <span className="muted2">×</span>
                <span className="text-[13.5px] font-bold">
                  {gap.technology_name ?? "Any technology"}
                </span>
                <span className="pill pill-gray ml-auto">
                  {gap.record_count} record{gap.record_count === 1 ? "" : "s"}
                </span>
              </div>
              <p className="mt-1.5 text-[12.5px] leading-relaxed muted">{gap.statement}</p>
              <p className="mt-1 text-[11.5px] leading-relaxed muted2">{gap.rationale}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Possible overlaps" hint={value.overlap_methods.join(" · ")}>
        <ul className="flex flex-col gap-2.5">
          {value.top_overlaps.length === 0 && (
            <li className="text-[12.5px] muted">
              No candidate pair clears the similarity floor.
            </li>
          )}
          {value.top_overlaps.map((pair) => (
            <li key={pair.id} className="card-soft p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="pill pill-blue">{pair.label}</span>
                <span className="ml-auto text-[12px] font-semibold tabular-nums">
                  score {pair.score.toFixed(2)}
                  {pair.token_similarity !== null &&
                    ` · token ${pair.token_similarity.toFixed(2)}`}
                  {` · entities ${pair.entity_overlap}`}
                </span>
              </div>
              <p className="mt-2 text-[12.5px] font-medium leading-snug">
                {pair.record_a.title}
              </p>
              <p className="mt-1 text-[12.5px] font-medium leading-snug">
                {pair.record_b.title}
              </p>
              {pair.evidence_excerpt && (
                <p className="mt-1.5 line-clamp-2 text-[11.5px] leading-relaxed muted2">
                  {pair.evidence_excerpt}
                </p>
              )}
              <p className="mt-1.5 text-[11px] muted2">
                Method: {pair.method}
                {pair.cross_source ? " · across different sources" : ""}
              </p>
            </li>
          ))}
        </ul>
      </Section>

      {value.insights.length > 0 && (
        <Section title="What the coverage pattern suggests">
          <ul className="flex flex-col gap-2.5">
            {value.insights.map((insight) => (
              <li key={insight.key} className="card-soft p-4">
                <p className="text-[13px] font-bold">{insight.title}</p>
                <p className="mt-1 text-[12.5px] leading-relaxed muted">{insight.detail}</p>
                <p className="mt-1 text-[11px] muted2">Basis: {insight.basis}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="Coverage notes" hint="The backend states its own limitations">
        <NoteLines notes={value.coverage.map((note) => note.message)} />
      </Section>
      <div className="card-soft p-4">
        <NoteLines notes={value.notes} />
      </div>

      {value.top_gaps.some((gap) => gap.records.length > 0) && (
        <Section
          title="Records behind the top gaps"
          hint="The thin side of each combination, so the label can be checked"
        >
          <div className="flex flex-col gap-2.5">
            {value.top_gaps
              .flatMap((gap) => gap.records.slice(0, 2))
              .slice(0, 6)
              .map((record) => (
                <RecordRow key={record.id} record={record} />
              ))}
          </div>
        </Section>
      )}
    </>
  );
}
