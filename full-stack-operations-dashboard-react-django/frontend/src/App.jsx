// NOT BUILT LOCALLY - see frontend/README.md
import { createContext, useContext, useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { api } from "./lib/api.js";
import { capabilities } from "./lib/permissions.js";
import Dashboard from "./pages/Dashboard.jsx";
import Downtime from "./pages/Downtime.jsx";
import Login from "./pages/Login.jsx";
import Users from "./pages/Users.jsx";
import WorkOrders from "./pages/WorkOrders.jsx";

const Session = createContext(null);
export const useSession = () => useContext(Session);

export default function App() {
  const [me, setMe] = useState(undefined);
  useEffect(() => { api.me().then(setMe).catch(() => setMe(null)); }, []);
  if (me === undefined) return <p className="pad muted">Loading...</p>;
  if (!me) return <Session.Provider value={{ me, setMe }}><Login /></Session.Provider>;
  const caps = capabilities(me);
  return (
    <Session.Provider value={{ me, setMe, caps }}>
      <nav className="topbar">
        <strong>Ops dashboard</strong>
        <NavLink to="/">KPIs</NavLink>
        <NavLink to="/work-orders">Work orders</NavLink>
        <NavLink to="/downtime">Downtime</NavLink>
        {caps.manageUsers && <NavLink to="/users">Users</NavLink>}
        <span className="grow" />
        <span className="muted">{me.user.name} ({me.user.role})</span>
        <button className="link" onClick={() => api.logout().then(() => setMe(null))}>Sign out</button>
      </nav>
      <main className="pad">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/work-orders" element={<WorkOrders />} />
          <Route path="/downtime" element={<Downtime />} />
          <Route path="/users" element={caps.manageUsers ? <Users /> : <Navigate to="/" />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </Session.Provider>
  );
}
