// NOT BUILT LOCALLY - see frontend/README.md
import { useEffect, useState } from "react";
import { api } from "../lib/api.js";

const ROLES = ["operator", "supervisor", "manager", "admin"];

export default function Users() {
  const [users, setUsers] = useState([]);
  const [sites, setSites] = useState([]);
  const [error, setError] = useState(null);
  const load = () => Promise.all([api.users(), api.sites()]).then(([u, s]) => { setUsers(u.items); setSites(s.items); });
  useEffect(() => { load(); }, []);

  async function change(user, data) {
    try { await api.updateUser(user.id, data); setError(null); load(); } catch (e) { setError(e.message); }
  }
  const toggleSite = (u, code) => change(u, { sites: u.sites.includes(code) ? u.sites.filter((c) => c !== code) : [...u.sites, code] });

  return (
    <section>
      <h1>Users and permissions</h1>
      {error && <p className="alert">{error}</p>}
      <table className="table">
        <thead><tr><th>User</th><th>Role</th><th>Sites</th><th>Active</th></tr></thead>
        <tbody>{users.map((u) => (
          <tr key={u.id}>
            <td>{u.name}<br /><span className="small muted">{u.username}</span></td>
            <td><select value={u.role} onChange={(e) => change(u, { role: e.target.value })} aria-label={`Role of ${u.username}`}>
              {ROLES.map((r) => <option key={r}>{r}</option>)}</select></td>
            <td>{sites.map((s) => (
              <label key={s.id} className="chip"><input type="checkbox" checked={u.sites.includes(s.code)} onChange={() => toggleSite(u, s.code)} />{s.code}</label>
            ))}</td>
            <td><input type="checkbox" checked={u.is_active} onChange={(e) => change(u, { is_active: e.target.checked })} aria-label="Active" /></td>
          </tr>))}
        </tbody>
      </table>
    </section>
  );
}
