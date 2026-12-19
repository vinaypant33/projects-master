"""CSV exports for spreadsheets and BI tools."""
import csv

from django.http import HttpResponse

from .. import kpis
from ..access import visible_sites
from ..http import api_view
from .kpi import _period
from .work_orders import collection as work_order_list

KPI_COLUMNS = ["completed", "on_time_rate", "throughput_units", "avg_cycle_hours", "estimate_accuracy",
               "labor_utilization", "availability", "downtime_hours", "backlog_open", "overdue_open"]


def _csv(filename: str, header: list, rows) -> HttpResponse:
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(resp)
    writer.writerow(header)
    writer.writerows(rows)
    return resp


@api_view(perm="operations.view_workorder")
def kpi_daily(request):
    """One row per site and day."""
    days, first, last = _period(request)
    rows = []
    for site in visible_sites(request.user):
        for day in kpis.daily_series([site], first, last):
            rows.append([day["date"], site.code] + [day[c] for c in KPI_COLUMNS])
    return _csv(f"kpis_{first}_{last}.csv", ["date", "site"] + KPI_COLUMNS, rows)


@api_view(perm="operations.view_workorder")
def work_orders(request):
    """The work order list with the same filters as /api/work-orders (up to 5,000 rows)."""
    query = request.GET.copy()
    query["per_page"], query["page"] = "200", "1"
    rows, page = [], 1
    while len(rows) < 5000:
        query["page"] = str(page)
        request.GET = query
        data = work_order_list.__wrapped__(request)
        for w in data["items"]:
            rows.append([w["id"], w["site"]["code"], w["kind"], w["title"], w["status"], w["priority_label"],
                         w["assignee"]["name"] if w["assignee"] else "", w["planned_start"], w["due_at"],
                         w["completed_at"] or "", w["estimated_hours"], w["actual_hours"] or "", w["units_done"],
                         "yes" if w["is_late"] else "no"])
        if page >= data["pages"]:
            break
        page += 1
    return _csv("work_orders.csv", ["id", "site", "kind", "title", "status", "priority", "assignee", "planned_start",
                                    "due_at", "completed_at", "estimated_hours", "actual_hours", "units_done", "late"],
                rows)
