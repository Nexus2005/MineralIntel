"use client";

import type { TrendSeries } from "@/lib/types";

/**
 * Multi-series line chart for the trends page.
 *
 * Honesty rules baked in, same spirit as WorldMap:
 * - the x axis spans the scope's own observed years, nothing wider;
 * - a quiet year *inside* a series' own first-to-last span is a real zero
 *   (the corpus counts records, so no records that year = 0) and is drawn;
 * - before a series' first, or after its last, dated record the line simply
 *   stops: absence of data is never drawn as zero;
 * - when the whole scope covers a single year there is no slope to read, so
 *   the chart says so and renders labelled points instead of a flat line.
 */

const WIDTH = 760;
const HEIGHT = 240;
const PAD = { top: 18, right: 16, bottom: 28, left: 44 };

export function seriesColour(index: number): string {
  return `var(--series-${(index % 6) + 1})`;
}

/** One plottable point per calendar year across the series' own span. */
function spanPoints(line: TrendSeries): { year: number; count: number }[] {
  if (line.points.length === 0) return [];
  const byYear = new Map(line.points.map((point) => [point.year, point.count]));
  const sorted = [...line.points].sort((a, b) => a.year - b.year);
  const first = sorted[0]?.year;
  const last = sorted[sorted.length - 1]?.year;
  if (first == null || last == null) return [];
  const filled: { year: number; count: number }[] = [];
  for (let year = first; year <= last; year += 1) {
    filled.push({ year, count: byYear.get(year) ?? 0 });
  }
  return filled;
}

export default function TrendLines({
  series,
  minYear,
  maxYear,
}: {
  series: TrendSeries[];
  minYear: number;
  maxYear: number;
}) {
  const span = Math.max(maxYear - minYear, 1);
  const singleYear = minYear === maxYear;
  const peak = Math.max(
    ...series.flatMap((line) => line.points.map((point) => point.count)),
    1,
  );
  const x = (year: number) =>
    PAD.left + ((year - minYear) / span) * (WIDTH - PAD.left - PAD.right);
  const y = (count: number) =>
    PAD.top + (1 - count / peak) * (HEIGHT - PAD.top - PAD.bottom);

  const ticks = [...new Set([0, Math.round(peak / 2), peak])];
  const yearCount = span + 1;
  const yearStep = Math.max(1, Math.ceil(yearCount / 12));
  const yearTicks: number[] = [];
  for (let year = minYear; year <= maxYear; year += yearStep) yearTicks.push(year);
  if (yearTicks[yearTicks.length - 1] !== maxYear && span <= 40) yearTicks.push(maxYear);

  const label = `Records per year from ${minYear} to ${maxYear} across ${series.length} series`;

  return (
    <figure className="card-soft p-4">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="h-auto w-full" role="img" aria-label={label}>
        {ticks.map((tick) => (
          <g key={tick}>
            <line
              x1={PAD.left}
              x2={WIDTH - PAD.right}
              y1={y(tick)}
              y2={y(tick)}
              stroke={tick === 0 ? "var(--line)" : "var(--line-soft)"}
              strokeWidth={1}
            />
            <text x={PAD.left - 6} y={y(tick) + 3.5} textAnchor="end" fontSize={10} fill="var(--mut2)">
              {tick}
            </text>
          </g>
        ))}
        {yearTicks.map((year) => (
          <text key={year} x={x(year)} y={HEIGHT - PAD.bottom + 16} textAnchor="middle" fontSize={10} fill="var(--mut2)">
            {year}
          </text>
        ))}
        {singleYear ? (
          <SingleYearMarks series={series} minYear={minYear} x={x} y={y} />
        ) : (
          series.map((line, index) => {
            const points = spanPoints(line);
            if (points.length === 0) return null;
            const path = points.map((point) => `${x(point.year)},${y(point.count)}`).join(" ");
            const showDots = yearCount <= 20;
            return (
              <g key={line.key}>
                <polyline
                  points={path}
                  fill="none"
                  stroke={seriesColour(index)}
                  strokeWidth={2.25}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                {showDots &&
                  points.map((point) => (
                    <circle
                      key={point.year}
                      cx={x(point.year)}
                      cy={y(point.count)}
                      r={3}
                      fill={seriesColour(index)}
                    >
                      <title>{`${line.label}: ${point.count} in ${point.year}`}</title>
                    </circle>
                  ))}
              </g>
            );
          })
        )}
      </svg>
      <figcaption className="mt-2 text-[11.5px] leading-relaxed muted">
        {singleYear
          ? `Only ${minYear} has dated records in this scope, so there is no slope to read yet.`
          : "A quiet year inside a series' own span is drawn at zero; a line stops where that series' dated records begin or end."}
      </figcaption>
    </figure>
  );
}

function SingleYearMarks({
  series,
  minYear,
  x,
  y,
}: {
  series: TrendSeries[];
  minYear: number;
  x: (year: number) => number;
  y: (count: number) => number;
}) {
  return (
    <>
      <line x1={x(minYear)} x2={x(minYear)} y1={PAD.top} y2={HEIGHT - PAD.bottom} stroke="var(--line)" strokeWidth={1} />
      {series.map((line, index) => {
        const point = line.points[0];
        if (!point) return null;
        return (
          <g key={line.key}>
            <circle cx={x(minYear)} cy={y(point.count)} r={4.5} fill={seriesColour(index)}>
              <title>{`${line.label}: ${point.count} in ${minYear}`}</title>
            </circle>
            <text x={x(minYear) + 10} y={y(point.count) + 3.5} fontSize={10.5} fill="var(--ink)">
              {point.count}
            </text>
          </g>
        );
      })}
    </>
  );
}
