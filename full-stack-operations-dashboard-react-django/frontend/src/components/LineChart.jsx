// NOT BUILT LOCALLY - see frontend/README.md
// Dependency-free SVG line chart; gaps where a day has no value.
import { linePoints } from "../lib/kpi.js";

export default function LineChart({ series, field, width = 560, height = 140, label }) {
  const pts = linePoints(series, field, width, height);
  const path = pts.reduce((acc, p, i) => {
    if (p.y === null) return acc;
    const prev = pts[i - 1];
    return acc + (prev && prev.y !== null ? ` L${p.x},${p.y}` : ` M${p.x},${p.y}`);
  }, "");
  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
        <line x1="0" y1={height - 4} x2={width} y2={height - 4} className="axis" />
        <path d={path} className="line" />
      </svg>
      <figcaption className="small muted">{label}: {series[0]?.date} to {series[series.length - 1]?.date}</figcaption>
    </figure>
  );
}
