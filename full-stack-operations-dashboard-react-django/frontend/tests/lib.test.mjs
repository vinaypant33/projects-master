import { test } from "node:test";
import assert from "node:assert/strict";

import { ApiError, createApi } from "../src/lib/api.js";
import { COLUMNS, groupByStatus, progress } from "../src/lib/board.js";
import { delta, formatKpi, linePoints, targetStatus } from "../src/lib/kpi.js";
import { capabilities } from "../src/lib/permissions.js";

function fakeFetch(responses) {
  const calls = [];
  return {
    calls,
    fetchImpl: async (url, opts) => {
      calls.push({ url, ...opts });
      const { status = 200, body, type = "application/json" } = responses.shift();
      return { ok: status < 400, status, headers: { get: () => type }, json: async () => body, text: async () => body };
    },
  };
}

test("api fetches a CSRF token before the first write and uses the rotated one after login", async () => {
  const { fetchImpl, calls } = fakeFetch([
    { body: { csrf_token: "pre-login" } },
    { body: { user: { role: "operator" }, csrf_token: "post-login", permissions: [] } },
    { body: { status: "in_progress" } },
  ]);
  const api = createApi({ fetchImpl });
  await api.login("op", "pw");
  await api.transition(7, "start");
  assert.equal(calls[0].url, "/api/auth/csrf");
  assert.equal(calls[1].headers["X-CSRFToken"], "pre-login");
  assert.equal(calls[2].headers["X-CSRFToken"], "post-login");
  assert.deepEqual(JSON.parse(calls[2].body), { action: "start" });
});

test("api errors carry Django form field messages", async () => {
  const { fetchImpl } = fakeFetch([
    { body: { csrf_token: "t" } },
    { status: 422, body: { error: "Please correct the highlighted fields.", fields: { due_at: ["Due date must be after the planned start."] } } },
  ]);
  const api = createApi({ fetchImpl });
  await assert.rejects(api.createWorkOrder({}), (e) => e instanceof ApiError && e.status === 422 && e.fields.due_at.length === 1);
});

test("query strings and export urls", () => {
  const api = createApi({ fetchImpl: async () => {} });
  assert.equal(api.query({ status: ["planned", "blocked"], q: "", site: 2 }), "?status=planned%2Cblocked&site=2");
  assert.equal(api.exportUrl("kpis", { days: 30 }), "/api/kpis/export.csv?days=30");
});

test("kpi formatting and deltas know which direction is good", () => {
  assert.equal(formatKpi("on_time_rate", 0.7957), "79.6%");
  assert.equal(formatKpi("avg_cycle_hours", 3.74), "3.7 h");
  assert.equal(formatKpi("throughput_units", 529666), "529,666");
  assert.equal(formatKpi("availability", null), "-");
  assert.deepEqual(delta("on_time_rate", 0.7957, 0.7927), { diff: 0.0030000000000000027, text: "+0.3 pts", good: true });
  assert.equal(delta("avg_cycle_hours", 3.74, 3.65).good, false);   // slower is worse
  assert.equal(delta("overdue_open", 14, 0).text, "new");
  assert.equal(delta("estimate_accuracy", 1.05, 1.2).good, true);   // closer to 1.0
  assert.equal(delta("completed", 5, 5).good, null);
});

test("target status bands", () => {
  assert.equal(targetStatus(0.95, 0.9), "ok");
  assert.equal(targetStatus(0.87, 0.9), "warn");
  assert.equal(targetStatus(0.62, 0.9), "bad");
  assert.equal(targetStatus(null, 0.9), "unknown");
});

test("line points scale into the box and keep gaps", () => {
  const pts = linePoints([{ v: 0 }, { v: 10 }, { v: null }, { v: 5 }], "v", 100, 50);
  assert.equal(pts.length, 4);
  assert.deepEqual(pts[0], { x: 4, y: 46 });
  assert.equal(Math.round(pts[1].x), 35);   // 4 + (100 - 8) / 3
  assert.equal(pts[1].y, 4);                  // the maximum touches the top padding
  assert.equal(pts[2].y, null);
});

test("board groups and orders work for the floor", () => {
  const wo = (id, status, priority, is_late, due_at) => ({ id, status, priority, is_late, due_at, units_planned: 10, units_done: 4 });
  const cols = groupByStatus([wo(1, "planned", 2, false, "2026-03-02T10:00Z"), wo(2, "planned", 4, false, "2026-03-02T12:00Z"),
                              wo(3, "planned", 1, true, "2026-03-02T09:00Z"), wo(4, "cancelled", 2, false, "x")]);
  assert.deepEqual(Object.keys(cols), COLUMNS.map((c) => c.status));
  assert.deepEqual(cols.planned.map((w) => w.id), [3, 2, 1]);       // late first, then priority
  assert.equal(progress(cols.planned[0]), 0.4);
});

test("capabilities follow Django permissions", () => {
  const operator = { permissions: ["operations.view_workorder", "operations.change_workorder", "operations.add_downtime"] };
  const manager = { permissions: [...operator.permissions, "operations.add_workorder", "operations.view_all_sites", "operations.manage_targets"] };
  assert.equal(capabilities(operator).planWork, false);
  assert.equal(capabilities(operator).reportDowntime, true);
  assert.equal(capabilities(manager).allSites, true);
  assert.equal(capabilities(manager).manageUsers, false);
});
