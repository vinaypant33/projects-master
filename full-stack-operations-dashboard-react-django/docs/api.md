# API reference

All endpoints are under `/api`, take and return JSON, and use the Django
session cookie. Writes need the CSRF token in `X-CSRFToken` (from
`GET /api/auth/csrf` before login, and from the login / `me` response after).
Errors: `{"error": "...", "fields": {"field": ["message"]}}` with 400, 401,
403, 404, 409 or 422.

| Method | Path | Permission | Notes |
|---|---|---|---|
| GET | `/auth/csrf` | - | sets the `csrftoken` cookie |
| POST | `/auth/login` | - | `{username, password}`; returns user, role, permissions, sites, new CSRF token |
| POST | `/auth/logout` | signed in | |
| GET | `/auth/me` | signed in | |
| GET | `/work-orders` | `view_workorder` | filters `site`, `status` (comma list), `kind`, `priority` (minimum), `assignee=me\|none`, `late=1`, `q`, `due_from`, `due_to`; `ordering`; `page`, `per_page` (max 200) |
| POST | `/work-orders` | `add_workorder` | site must be one of yours; `assignee` needs `assign_workorder` |
| GET | `/work-orders/<id>` | `view_workorder` | includes events and the `actions` you may take |
| PATCH | `/work-orders/<id>` | `change_workorder` | planning fields need `add_workorder`, `assignee` needs `assign_workorder`; done/cancelled are read-only |
| POST | `/work-orders/<id>/transition` | `change_workorder` | `{action: start\|block\|unblock\|complete\|cancel\|reopen, note, actual_hours, units_done}` |
| GET | `/work-orders/export.csv` | `view_workorder` | same filters as the list |
| GET | `/kpis/overview` | `view_workorder` | `days` (1-366), `site`; current vs previous period, per-site KPIs with target alerts, daily series |
| GET | `/kpis/export.csv` | `view_workorder` | one row per site and day |
| GET | `/sites` | `view_site` | your sites with teams and targets |
| PATCH | `/sites/<id>/targets` | `manage_targets` | `on_time_target`, `availability_target` (0-1) |
| GET, POST | `/downtime` | `view_downtime` / `add_downtime` | `open=1`, `site` |
| POST | `/downtime/<id>/close` | `change_downtime` | optional `ended_at` |
| GET, POST | `/users` | `auth.view_user` / `auth.add_user` | create with `username`, `password` (Django validators), `role`, `sites` |
| PATCH | `/users/<id>` | `auth.change_user` | `role`, `sites` (codes), `is_active`; you cannot demote or deactivate yourself |

## Roles

| Role | Adds |
|---|---|
| operator | view work orders and downtime at own sites; start, block, resume and complete work assigned to them (or unassigned); report downtime |
| supervisor | create and re-plan work orders, assign, cancel and reopen, close downtime |
| manager | every site (`view_all_sites`), change KPI targets |
| admin | manage users (Django superusers are admins) |

Roles are Django groups; permissions can also be granted to one person in
Django admin (`/admin/`).

## KPI definitions

Computed in `backend/operations/kpis.py` for a half-open range `[start, end)`:

| KPI | Definition |
|---|---|
| completed | work orders with `completed_at` in the range |
| on_time_rate | completed by their `due_at` / completed |
| throughput_units | sum of `units_done` of completed work |
| avg_cycle_hours | mean of `completed_at - started_at` |
| estimate_accuracy | actual hours / estimated hours of completed work |
| labor_utilization | actual hours / (team headcount x 8 h x days) |
| availability | 1 - downtime hours / (site scheduled hours per day x days) |
| backlog_open | open work (planned, in progress, blocked) at the end of the range, or now if the range ends later |
| overdue_open | open work past its due time at that same moment |

`manage.py compute_kpis --days N` stores daily values per site in
`KpiSnapshot`; the overview reads stored days and computes today live.
