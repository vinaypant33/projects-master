// KPI presentation: formatting, change vs the previous period, target status.

export const KPI_META = {
  on_time_rate: { label: "On-time completion", format: "pct", better: "up" },
  completed: { label: "Work orders completed", format: "int", better: "up" },
  throughput_units: { label: "Units processed", format: "int", better: "up" },
  avg_cycle_hours: { label: "Avg cycle time", format: "hours", better: "down" },
  availability: { label: "Equipment availability", format: "pct", better: "up" },
  labor_utilization: { label: "Labor utilization", format: "pct", better: "up" },
  estimate_accuracy: { label: "Actual / estimated hours", format: "ratio", better: "target1" },
  backlog_open: { label: "Open backlog", format: "int", better: "down" },
  overdue_open: { label: "Overdue now", format: "int", better: "down" },
};

export function formatKpi(key, value) {
  if (value === null || value === undefined) return "-";
  switch ((KPI_META[key] || {}).format) {
    case "pct": return `${(value * 100).toFixed(1)}%`;
    case "hours": return `${value.toFixed(1)} h`;
    case "ratio": return value.toFixed(2);
    default: return Math.round(value).toLocaleString("en-US");
  }
}

// Change vs previous period and whether it is good news.
export function delta(key, current, previous) {
  if (current === null || current === undefined || previous === null || previous === undefined) return null;
  const meta = KPI_META[key] || { better: "up" };
  const diff = current - previous;
  const pctPoints = meta.format === "pct";
  const text = pctPoints ? `${diff >= 0 ? "+" : ""}${(diff * 100).toFixed(1)} pts`
    : previous === 0 ? (diff === 0 ? "0%" : "new")
    : `${diff >= 0 ? "+" : ""}${((diff / Math.abs(previous)) * 100).toFixed(0)}%`;
  let good;
  if (meta.better === "up") good = diff >= 0;
  else if (meta.better === "down") good = diff <= 0;
  else good = Math.abs(current - 1) <= Math.abs(previous - 1);
  return { diff, text, good: diff === 0 ? null : good };
}

export function targetStatus(value, target) {
  if (value === null || value === undefined) return "unknown";
  if (value >= target) return "ok";
  return value >= target - 0.05 ? "warn" : "bad";
}

// Shape the daily series for a simple SVG line: [{x, y}] scaled to width/height.
export function linePoints(series, key, width, height, pad = 4) {
  const values = series.map((d) => d[key]).filter((v) => v !== null && v !== undefined);
  if (!values.length) return [];
  const max = Math.max(...values), min = Math.min(0, ...values);
  const span = max - min || 1;
  return series.map((d, i) => ({
    x: pad + (series.length === 1 ? 0 : (i * (width - 2 * pad)) / (series.length - 1)),
    y: d[key] === null || d[key] === undefined ? null : height - pad - ((d[key] - min) / span) * (height - 2 * pad),
  }));
}
