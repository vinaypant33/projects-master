// NOT BUILT LOCALLY - see frontend/README.md
import { useState } from "react";
import { useSession } from "../App.jsx";
import { api } from "../lib/api.js";

export default function Login() {
  const { setMe } = useSession();
  const [form, setForm] = useState({ username: "", password: "" });
  const [error, setError] = useState(null);
  async function submit(e) {
    e.preventDefault();
    try { setMe(await api.login(form.username, form.password)); } catch (err) { setError(err.message); }
  }
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  return (
    <form className="card narrow" onSubmit={submit}>
      <h1>Operations dashboard</h1>
      {error && <p className="alert">{error}</p>}
      <label>Username <input name="username" autoComplete="username" value={form.username} onChange={change} required /></label>
      <label>Password <input name="password" type="password" autoComplete="current-password" value={form.password} onChange={change} required /></label>
      <button type="submit">Sign in</button>
    </form>
  );
}
