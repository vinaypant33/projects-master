// Fetch wrapper for the Django API: session cookie + Django CSRF token
// (X-CSRFToken header), JSON errors turned into ApiError.

export class ApiError extends Error {
  constructor(status, message, fields = {}) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export function createApi({ fetchImpl = globalThis.fetch, base = "/api" } = {}) {
  let csrf = null;

  async function request(method, path, body) {
    if (UNSAFE.has(method) && !csrf) {
      csrf = (await request("GET", "/auth/csrf")).csrf_token; // sets the csrftoken cookie too
    }
    const headers = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (UNSAFE.has(method)) headers["X-CSRFToken"] = csrf;
    const res = await fetchImpl(base + path, { method, headers, credentials: "same-origin",
                                               body: body === undefined ? undefined : JSON.stringify(body) });
    const type = res.headers.get("content-type") || "";
    if (type.includes("text/csv")) return res.text();
    const data = type.includes("application/json") ? await res.json() : null;
    if (!res.ok) throw new ApiError(res.status, (data && data.error) || `Request failed (${res.status})`, (data && data.fields) || {});
    return data;
  }

  const q = (params = {}) => {
    const parts = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "" && !(Array.isArray(v) && !v.length))
      .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(Array.isArray(v) ? v.join(",") : v)}`);
    return parts.length ? "?" + parts.join("&") : "";
  };

  return {
    query: q,
    async login(username, password) {
      const me = await request("POST", "/auth/login", { username, password });
      csrf = me.csrf_token; // Django rotates the token at login
      return me;
    },
    async me() {
      const me = await request("GET", "/auth/me");
      csrf = me.csrf_token;
      return me;
    },
    logout: () => request("POST", "/auth/logout").finally(() => { csrf = null; }),
    overview: (params) => request("GET", "/kpis/overview" + q(params)),
    workOrders: (params) => request("GET", "/work-orders" + q(params)),
    workOrder: (id) => request("GET", `/work-orders/${id}`),
    createWorkOrder: (data) => request("POST", "/work-orders", data),
    updateWorkOrder: (id, data) => request("PATCH", `/work-orders/${id}`, data),
    transition: (id, action, extra = {}) => request("POST", `/work-orders/${id}/transition`, { action, ...extra }),
    sites: () => request("GET", "/sites"),
    setTargets: (id, data) => request("PATCH", `/sites/${id}/targets`, data),
    downtime: (params) => request("GET", "/downtime" + q(params)),
    reportDowntime: (data) => request("POST", "/downtime", data),
    closeDowntime: (id) => request("POST", `/downtime/${id}/close`, {}),
    users: () => request("GET", "/users"),
    updateUser: (id, data) => request("PATCH", `/users/${id}`, data),
    exportUrl: (kind, params) => `${base}/${kind === "kpis" ? "kpis" : "work-orders"}/export.csv${q(params)}`,
  };
}

export const api = createApi();
