"use client";

import { useMemo, useState } from "react";

import {
  COUNTRY_SHAPES,
  MAP_HEIGHT,
  MAP_WIDTH,
  SHAPE_BY_ISO2,
  countryName,
} from "@/lib/geo";
import type { MapCountryRow } from "@/lib/types";

/**
 * The bundled world map, with one bubble per country that has records.
 *
 * Two honesty rules are built in rather than left to the caller:
 *
 * - a country with no records is drawn as plain land, never as "zero activity" —
 *   the payload cannot distinguish "no records" from "records whose authors
 *   listed no country";
 * - a country that has records but no shape at this map scale is NOT drawn, and
 *   is named in the readout instead, so a bubble can never be quietly missing.
 */

const MIN_RADIUS = 5;
const MAX_RADIUS = 27;

/** Area-proportional: twice the area carries twice the records. */
export function bubbleRadius(count: number, maxCount: number): number {
  if (maxCount <= 0) return MIN_RADIUS;
  return MIN_RADIUS + (MAX_RADIUS - MIN_RADIUS) * Math.sqrt(count / maxCount);
}

export interface WorldMapProps {
  data: MapCountryRow[];
  selected?: string | null;
  onSelect?: (iso2: string) => void;
  /** Dashboard variant: no labels, no pointer, no hover readout. */
  compact?: boolean;
}

export function WorldMap({
  data,
  selected = null,
  onSelect,
  compact = false,
}: WorldMapProps) {
  const [hovered, setHovered] = useState<string | null>(null);

  const { counts, maxCount, drawable, shapeless } = useMemo(() => {
    const counts = new Map<string, number>();
    for (const row of data) {
      counts.set(row.country_code, row.document_count);
    }
    const maxCount = data.reduce((max, row) => Math.max(max, row.document_count), 0);
    return {
      counts,
      maxCount,
      drawable: data.filter((row) => SHAPE_BY_ISO2.has(row.country_code)),
      shapeless: data.filter((row) => !SHAPE_BY_ISO2.has(row.country_code)),
    };
  }, [data]);

  const active = hovered ?? selected;

  return (
    <div className="flex flex-col gap-3">
      <svg
        viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
        className="h-auto w-full"
        role="img"
        aria-label={`World map of author affiliation for ${drawable.length} countries`}
      >
        <g>
          {COUNTRY_SHAPES.map((shape, index) => {
            const iso2 = shape.iso2;
            const count = iso2 ? counts.get(iso2) : undefined;
            const isActive = iso2 != null && iso2 === active;
            return (
              <path
                key={`${iso2 ?? "unmapped"}-${index}`}
                d={shape.path}
                fill={count ? "var(--accent)" : "var(--map-land)"}
                fillOpacity={count ? (isActive ? 0.5 : 0.26) : 1}
                stroke={isActive ? "var(--accent-strong)" : "var(--map-land-line)"}
                strokeWidth={isActive ? 1.2 : 0.5}
                className={compact || !iso2 ? undefined : "cursor-pointer"}
                onClick={compact || !iso2 ? undefined : () => onSelect?.(iso2)}
                onMouseEnter={compact || !iso2 ? undefined : () => setHovered(iso2)}
                onMouseLeave={compact ? undefined : () => setHovered(null)}
              >
                {!compact && (
                  <title>
                    {iso2 ? countryName(iso2) : shape.atlasName}
                    {count ? ` — ${count} record(s)` : " — no records in scope"}
                  </title>
                )}
              </path>
            );
          })}
        </g>

        <g>
          {drawable.map((row) => {
            const shape = SHAPE_BY_ISO2.get(row.country_code);
            if (!shape?.point) return null;
            const radius = bubbleRadius(row.document_count, maxCount);
            const [x, y] = shape.point;
            const isActive = row.country_code === active;
            return (
              <g
                key={row.country_code}
                className={compact ? undefined : "cursor-pointer"}
                onClick={compact ? undefined : () => onSelect?.(row.country_code)}
                onMouseEnter={
                  compact ? undefined : () => setHovered(row.country_code)
                }
                onMouseLeave={compact ? undefined : () => setHovered(null)}
              >
                {!compact && (
                  <title>
                    {countryName(row.country_code)} — {row.document_count} record(s)
                  </title>
                )}
                <circle
                  cx={x}
                  cy={y}
                  r={radius}
                  fill="var(--accent)"
                  fillOpacity={isActive ? 0.92 : 0.68}
                  stroke="var(--accent-strong)"
                  strokeWidth={isActive ? 2 : 1}
                />
                {radius >= 13 && (
                  <text
                    x={x}
                    y={y + 4}
                    textAnchor="middle"
                    fontSize={11}
                    fontWeight={700}
                    fill="var(--accent-ink)"
                  >
                    {row.document_count}
                  </text>
                )}
              </g>
            );
          })}
        </g>

      </svg>
      {!compact && (active || shapeless.length > 0) && (
        <div className="card-soft flex flex-wrap items-center gap-x-4 gap-y-1 p-3">
          {active && (
            <span className="text-[12.5px] font-semibold">
              {countryName(active)}
              <span className="ml-2 font-normal muted">
                {counts.get(active) ?? 0} record(s) with an author affiliation here
              </span>
            </span>
          )}
          {shapeless.length > 0 && (
            <span className="text-[11.5px] muted2">
              Not drawn — no shape at this map scale:{" "}
              {shapeless
                .map((row) => `${countryName(row.country_code)} (${row.document_count})`)
                .join(", ")}
            </span>
          )}
        </div>
      )}

    </div>
  );
}

/** Size legend, so a bubble's meaning is readable without hovering. */
export function BubbleLegend({ maxCount }: { maxCount: number }) {
  if (maxCount <= 0) return null;
  const stops = [1, Math.max(1, Math.round(maxCount / 2)), maxCount];
  return (
    <div className="flex items-end gap-4" aria-hidden="true">
      {stops.map((count) => (
        <span key={count} className="flex w-14 flex-col items-center gap-1">
          <svg width={2 * MAX_RADIUS} height={2 * MAX_RADIUS}>
            <circle
              cx={MAX_RADIUS}
              cy={MAX_RADIUS}
              r={bubbleRadius(count, maxCount)}
              fill="var(--accent)"
              fillOpacity={0.55}
              stroke="var(--accent-strong)"
              strokeWidth={1}
            />
          </svg>
          <span className="text-[11px] font-semibold muted2">{count}</span>
        </span>
      ))}
      <span className="pb-5 text-[11px] uppercase tracking-wider muted2">records</span>
    </div>
  );
}

