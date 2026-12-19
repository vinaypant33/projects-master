// NOT BUILT LOCALLY - see frontend/README.md
import { useEffect, useState } from "react";
import { useSession } from "../App.jsx";
import { api } from "../lib/api.js";

export default function Downtime() {
  const { me, caps } = useSession();
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ site: me.sites[0]?.id || "", asset: "", reason: "breakdown" });
  const [error, setError] = useState(null);
  const load = () => api.downtime().then((d) => setItems(d.items));
  useEffect(() => { load(); }, []);

  async function report(e) {
    e.preventDefault();
    try {
      await api.reportDowntime({ ...form, started_at: new Date().toISOString() });
      setForm({ ...form, asset: "" });
      load();
    } catch (err) { setError(err.fields ? Object.values(err.fields).flat().join(" ") : err.message); }
  }

  return (
    <section>
      <h1>Downtime</h1>
      {caps.reportDowntime && (
        <form className="card row" onSubmit={report}>
          <select value={form.site} onChange={(e) => setForm({ ...form, site: Number(e.target.value) })} aria-label="Site">
            {me.sites.map((s) => <option key={s.id} value={s.id}>{s.code}</option>)}
          </select>
          <input required placeholder="Asset (e.g. Conveyor 2)" value={form.asset} onChange={(e) => setForm({ ...form, asset: e.target.value })} />
          <select value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} aria-label="Reason">
            <option value="breakdown">Breakdown</option><option value="planned">Planned maintenance</option>
            <option value="no_power">Power outage</option><option value="other">Other</option>
          </select>
          <button type="submit">Report now</button>
        </form>
      )}
      {error && <p className="alert">{error}</p>}
      <table className="table">
        <thead><tr><th>Site</th><th>Asset</th><th>Reason</th><th>Started</th><th>Hours</th><th /></tr></thead>
        <tbody>{items.map((d) => (
          <tr key={d.id} className={d.open ? "bad" : ""}>
            <td>{d.site.code}</td><td>{d.asset}</td><td>{d.reason}</td><td>{new Date(d.started_at).toLocaleString()}</td>
            <td>{d.hours}{d.open && " (ongoing)"}</td>
            <td>{d.open && caps.closeDowntime && <button onClick={() => api.closeDowntime(d.id).then(load)}>Back in service</button>}</td>
          </tr>))}
        </tbody>
      </table>
    </section>
  );
}
