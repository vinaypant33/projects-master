// NOT BUILT LOCALLY - see frontend/README.md
import { useEffect, useState } from "react";
import { useSession } from "../App.jsx";
import KpiCard from "../components/KpiCard.jsx";
import LineChart from "../components/LineChart.jsx";
import { api } from "../lib/api.js";
import { formatKpi, targetStatus } from "../lib/kpi.js";

const HEADLINE = ["on_time_rate", "completed", "throughput_units", "avg_cycle_hours", "availability", "labor_utilization",
                  "backlog_open", "overdue_open"];

export default function Dashboard() {
  const { me, caps } = useSession();
  const [days, setDays] = useState(30);
  const [site, setSite] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setData(null);
    api.overview({ days, site }).then(setData).catch((e) => setError(e.message));
  }, [days, site]);

  async function editTarget(s) {
    const value = window.prompt(`On-time target for ${s.site.code} (0-1)`, s.targets.on_time_rate);
    if (value === null) return;
    try { await api.setTargets(s.site.id, { on_time_target: Number(value) }); setData(await api.overview({ days, site })); }
    catch (e) { setError(e.message); }
  }

  return (
    <section>
      <header className="row space">
        <h1>Operations KPIs</h1>
        <div className="row">
          <select value={site} onChange={(e) => setSite(e.target.value)} aria-label="Site">
            <option value="">{caps.allSites ? "All sites" : "My sites"}</option>
            {me.sites.map((s) => <option key={s.id} value={s.id}>{s.code} - {s.name}</option>)}
          </select>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Period">
            {[7, 30, 90].map((d) => <option key={d} value={d}>Last {d} days</option>)}
          </select>
          <a className="button secondary" href={api.exportUrl("kpis", { days })}>Export CSV</a>
        </div>
      </header>
      {error && <p className="alert">{error}</p>}
      {!data ? <p className="muted">Loading...</p> : (
        <>
          <div className="grid">
            {HEADLINE.map((k) => <KpiCard key={k} name={k} current={data.current[k]} previous={data.previous[k]} />)}
          </div>
          <div className="grid two">
            <div className="card"><LineChart series={data.daily} field="on_time_rate" label="On-time rate per day" /></div>
            <div className="card"><LineChart series={data.daily} field="throughput_units" label="Units per day" /></div>
          </div>
          <div className="card">
            <h2>Sites</h2>
            <table className="table">
              <thead><tr><th>Site</th><th>Completed</th><th>On time</th><th>Availability</th><th>Cycle</th><th>Backlog</th><th>Alerts</th></tr></thead>
              <tbody>
                {data.sites.map((s) => (
                  <tr key={s.site.id}>
                    <td>{s.site.code} {s.site.name}</td>
                    <td>{formatKpi("completed", s.completed)}</td>
                    <td className={targetStatus(s.on_time_rate, s.targets.on_time_rate)}>
                      {formatKpi("on_time_rate", s.on_time_rate)}
                      <span className="small muted"> / {formatKpi("on_time_rate", s.targets.on_time_rate)}</span>
                      {caps.editTargets && <button className="link small" onClick={() => editTarget(s)}> edit</button>}
                    </td>
                    <td className={targetStatus(s.availability, s.targets.availability)}>{formatKpi("availability", s.availability)}</td>
                    <td>{formatKpi("avg_cycle_hours", s.avg_cycle_hours)}</td>
                    <td>{s.backlog_open} ({s.overdue_open} overdue)</td>
                    <td>{s.alerts.length ? s.alerts.map((a) => a.kpi.replace("_", " ")).join(", ") : "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
