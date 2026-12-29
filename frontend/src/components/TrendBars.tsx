import type { YearCount } from "@/lib/types";

/**
 * Year-by-year bar chart.
 *
 * Kept deliberately dumb: bars are proportional to the tallest year, and the
 * count sits above each bar so the chart can be read without a tooltip. Years
 * with no records are whatever the API reports — the chart never interpolates
 * a gap into a zero, and `missing` states how many records are absent from the
 * chart entirely.
 */
export function TrendBars({
  data,
  missing = 0,
  height = 150,
}: {
  data: YearCount[];
  missing?: number;
  height?: number;
}) {
  if (data.length === 0) {
    return (
      <p className="text-[12.5px] muted">
        No dated records yet — run an ingestion from Data sources.
      </p>
    );
  }
  const ordered = [...data].sort((a, b) => a.year - b.year);
  const max = Math.max(...ordered.map((item) => item.count), 1);

  return (
    <div>
      <div className="flex items-end gap-2" style={{ height }}>
        {ordered.map((item) => (
          <div key={item.year} className="flex flex-1 flex-col items-center gap-1.5">
            <span className="text-[11px] font-bold tabular-nums">{item.count}</span>
            <span
              className="w-full max-w-[52px] rounded-t"
              style={{
                height: `${Math.max(4, (item.count / max) * 100)}%`,
                background:
                  "linear-gradient(180deg, var(--accent-strong) 0%, var(--accent) 100%)",
              }}
            />
          </div>
        ))}
      </div>
      <div className="mt-1.5 flex gap-2">
        {ordered.map((item) => (
          <span
            key={item.year}
            className="flex-1 text-center text-[11px] font-semibold tabular-nums muted2"
          >
            {item.year}
          </span>
        ))}
      </div>
      {missing > 0 && (
        <p className="mt-3 text-[11.5px] muted2">
          {missing.toLocaleString()} record(s) carry no publication date and are
          not plotted; they are counted everywhere else.
        </p>
      )}
    </div>
  );
}
