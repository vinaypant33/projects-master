// NOT BUILT LOCALLY - see frontend/README.md
import { useCallback, useEffect, useState } from "react";
import { useSession } from "../App.jsx";
import WorkOrderCard from "../components/WorkOrderCard.jsx";
import { api } from "../lib/api.js";
import { COLUMNS, groupByStatus } from "../lib/board.js";

export default function WorkOrders() {
  const { me, caps } = useSession();
  const [filters, setFilters] = useState({ site: "", assignee: "", late: "" });
  const [orders, setOrders] = useState([]);
  const [actions, setActions] = useState({});
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    const data = await api.workOrders({ ...filters, status: "planned,in_progress,blocked,done", per_page: 200, ordering: "due_at" });
    setOrders(data.items);
  }, [filters]);
  useEffect(() => { load().catch((e) => setError(e.message)); }, [load]);

  async function open(wo) {
    const d = await api.workOrder(wo.id);
    setDetail(d);
    setActions((a) => ({ ...a, [wo.id]: d.actions }));
  }
  async function act(wo, action, extra) {
    try {
      const updated = await api.transition(wo.id, action, extra);
      setActions((a) => ({ ...a, [wo.id]: updated.actions }));
      setOrders((list) => list.map((w) => (w.id === wo.id ? updated : w)));
      setError(null);
    } catch (e) { setError(e.message); }
  }

  const columns = groupByStatus(orders);
  return (
    <section>
      <header className="row space">
        <h1>Work orders</h1>
        <div className="row">
          <select value={filters.site} onChange={(e) => setFilters({ ...filters, site: e.target.value })} aria-label="Site">
            <option value="">All my sites</option>
            {me.sites.map((s) => <option key={s.id} value={s.id}>{s.code}</option>)}
          </select>
          <label className="chip"><input type="checkbox" checked={filters.assignee === "me"}
            onChange={(e) => setFilters({ ...filters, assignee: e.target.checked ? "me" : "" })} /> Mine</label>
          <label className="chip"><input type="checkbox" checked={filters.late === "1"}
            onChange={(e) => setFilters({ ...filters, late: e.target.checked ? "1" : "" })} /> Late</label>
          <a className="button secondary" href={api.exportUrl("work-orders", filters)}>Export CSV</a>
        </div>
      </header>
      {error && <p className="alert">{error}</p>}
      <div className="board">
        {COLUMNS.map((c) => (
          <div key={c.status} className="column">
            <h2>{c.title} <span className="muted">{columns[c.status].length}</span></h2>
            {columns[c.status].slice(0, 50).map((wo) => (
              <WorkOrderCard key={wo.id} wo={wo} actions={actions[wo.id] || []} onAction={act} onOpen={open} />
            ))}
          </div>
        ))}
      </div>
      {detail && (
        <aside className="drawer card">
          <button className="link" onClick={() => setDetail(null)}>Close</button>
          <h2>WO-{detail.id} {detail.title}</h2>
          <p className="small">{detail.site.code} - {detail.team ? detail.team.name : "no team"} - estimated {detail.estimated_hours} h
            {detail.actual_hours !== null && `, actual ${detail.actual_hours} h`}</p>
          {caps.assign && detail.assignee?.id !== me.user.id && detail.status !== "done" && (
            <button onClick={async () => setDetail(await api.updateWorkOrder(detail.id, { assignee: me.user.id }))}>Assign to me</button>
          )}
          <ol className="small">{detail.events.map((e, i) => <li key={i}>{new Date(e.at).toLocaleString()} {e.actor?.name}: {e.action} {e.note && `- ${e.note}`}</li>)}</ol>
        </aside>
      )}
    </section>
  );
}
