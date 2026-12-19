# Full-Stack Operations Dashboard (React + Django)

A dashboard for running warehouse and site operations: work orders move
across a board (planned, in progress, blocked, done), downtime is reported
from the floor, and managers see KPIs per site against targets. Who can see
and do what is controlled with Django groups and permissions, scoped to the
sites each person works at.

**My role:** Full-Stack Developer

* **Backend:** Django 5 with a JSON API on plain Django views (Django REST
  framework was not available), Django forms for validation, session auth
  with Django's CSRF protection, Django admin for back-office edits. Fully
  tested with the Django test runner.
* **Frontend:** React 18 + Vite. **Not built locally:** there was no npm
  access where this was written, so the JSX has never been bundled or run in
  a browser. The dependency-free modules in `frontend/src/lib/` (API client,
  KPI formatting and target checks, board grouping, permission checks) are
  tested with `node --test`. CI contains a first, allowed-to-fail build job.

## What it does

| Area | Details |
|---|---|
| Sign-in | Django sessions; the SPA gets a CSRF token from `/api/auth/csrf`, Django rotates it at login |
| Roles | operator < supervisor < manager < admin, as Django groups with cumulative permissions (created on `migrate`); per-person tweaks in Django admin |
| Site scoping | operators and supervisors only see sites they are members of; other sites' work orders answer 404; managers see all |
| Work orders | create, re-plan, assign; state machine `planned -> in_progress <-> blocked -> done`, cancel and reopen for supervisors; block/cancel need a reason, completion needs hours worked; every change is an event |
| Downtime | operators report, supervisors close; feeds equipment availability |
| KPIs | on-time rate, throughput, cycle time, estimate accuracy, labor utilization, availability, backlog, overdue; current vs previous period; per-site targets with alerts; daily series |
| Snapshots | `manage.py compute_kpis` stores daily KPIs per site; the dashboard reads stored days and computes today live |
| Exports | CSV of daily KPIs per site and of filtered work orders |
| Users | admins create users (Django password validators), change roles and sites, deactivate |

Endpoint list, permissions and KPI formulas: [`docs/api.md`](docs/api.md).

## Run it

```bash
cd backend
python manage.py migrate
python manage.py seed_demo --days 90     # 4 sites, 6 demo users, ~2,700 work orders, KPI snapshots
python manage.py runserver               # API on :8000, Django admin at /admin/
python manage.py test                    # 25 tests

node --test frontend/tests/*.test.mjs    # 8 tests for the frontend lib (from the repo root)
cd frontend && npm install && npm run dev   # needs npm (not done here); proxies /api to :8000
```

Demo accounts are listed in
`backend/operations/management/commands/seed_demo.py` (local use only).

## Layout

```
backend/opsdash/                  settings (env-driven, secure cookies when DEBUG is off), urls
backend/operations/models.py      Site, Team, Membership, WorkOrder, WorkOrderEvent, Downtime, KpiSnapshot
backend/operations/access.py      roles -> permissions, site scoping
backend/operations/http.py        api_view decorator, JSON errors, form validation helper
backend/operations/forms.py       Django forms for input
backend/operations/workflow.py    work order state machine
backend/operations/kpis.py        KPI definitions
backend/operations/views/         auth, work_orders, kpi, downtime, users, exports
backend/operations/management/    seed_demo, compute_kpis
backend/operations/tests/         Django tests
frontend/src/lib/                 api.js, kpi.js, board.js, permissions.js (tested)
frontend/src/{components,pages}/  KPI cards, SVG line chart, board, dashboard, downtime, users (not built)
```

## Results on the demo data

`seed_demo --days 90`: four sites with different habits (BLR runs late, MUM
has frequent breakdowns), 2,764 work orders, 360 daily snapshots. Last 30
days, all sites (manager view):

| | Last 30 days | Previous 30 days |
|---|---|---|
| Work orders completed | 876 | 907 |
| On-time completion | 79.6% | 79.3% |
| Units processed | 529,666 | 524,536 |
| Avg cycle time | 3.74 h | 3.65 h |
| Actual / estimated hours | 1.11 | 1.10 |
| Equipment availability | 95.7% | 96.7% |

| Site | Completed | On time | Availability | Cycle | Alerts |
|---|---|---|---|---|---|
| BLR | 226 | 62.0% | 96.6% | 4.39 h | on-time |
| DEL | 217 | 87.1% | 97.9% | 3.52 h | on-time |
| MUM | 215 | 80.9% | 89.1% | 3.93 h | on-time, availability |
| PUN | 218 | 89.0% | 99.1% | 3.10 h | on-time |

(Default targets: 90% on time, 95% availability.) The 30- and 90-day overview
requests each took under 0.1 s with snapshots; an operator at BLR sees only
BLR's 226 completions.

Two real bugs were found while testing: the work-order list crashed on
orders marked done without a completion time (possible through Django
admin), and today's "overdue" count used the end of the day instead of the
current time, so work due later today counted as overdue.

## Next steps

- Build the React app (CI job), then component tests with Vitest
- PostgreSQL and a scheduled `compute_kpis` (cron or Celery beat)
- Shift calendars per site for utilization instead of a flat 8 h per person
- Real-time board updates (server-sent events)
