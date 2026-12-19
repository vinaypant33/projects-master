// NOT BUILT LOCALLY - see frontend/README.md
import { KPI_META, delta, formatKpi } from "../lib/kpi.js";

export default function KpiCard({ name, current, previous }) {
  const d = delta(name, current, previous);
  return (
    <div className="card kpi">
      <span className="muted small">{KPI_META[name].label}</span>
      <strong>{formatKpi(name, current)}</strong>
      {d && <span className={`small ${d.good === null ? "muted" : d.good ? "good" : "bad"}`}>{d.text} vs previous period</span>}
    </div>
  );
}
