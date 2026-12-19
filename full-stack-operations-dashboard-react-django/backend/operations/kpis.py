"""KPI definitions. Everything the dashboard shows is computed here, for one
site (or several) over a half-open time range [start, end).

    completed            work orders finished in the range
    on_time_rate         share of those finished by their due time
    throughput_units     units processed (picked lines, packed parcels ...)
    avg_cycle_hours      mean time from start to completion
    estimate_accuracy    actual hours / estimated hours (1.0 = perfect planning)
    labor_utilization    hours booked on finished work / staffed hours (headcount x 8 h x days)
    availability         1 - downtime / scheduled operating hours
    backlog_open         open work at the end of the range, or now if the range ends in the future
    overdue_open         open work already past its due time at that moment
"""
import datetime as dt
from statistics import mean

from django.db.models import Q, Sum
from django.utils import timezone

from .models import Downtime, Team, WorkOrder

OPEN = ["planned", "in_progress", "blocked"]
STAFFED_HOURS_PER_PERSON = 8


def _overlap_hours(start, end, a, b) -> float:
    lo, hi = max(start, a), min(end, b)
    return max(0.0, (hi - lo).total_seconds() / 3600)


def compute(sites, start: dt.datetime, end: dt.datetime) -> dict:
    site_ids = [s.id for s in sites]
    days = (end - start).total_seconds() / 86400
    done = list(WorkOrder.objects.filter(site_id__in=site_ids, status="done", completed_at__gte=start,
                                         completed_at__lt=end)
                .values("completed_at", "due_at", "started_at", "units_done", "actual_hours", "estimated_hours"))
    on_time = sum(1 for w in done if w["completed_at"] <= w["due_at"])
    cycles = [(w["completed_at"] - w["started_at"]).total_seconds() / 3600 for w in done if w["started_at"]]
    actual = sum(float(w["actual_hours"] or 0) for w in done)
    estimated = sum(float(w["estimated_hours"]) for w in done)

    # For a range that ends in the future (today), judge backlog and lateness as
    # of now: work due at 18:00 is not overdue at 10:00 just because the day ends later.
    as_of = min(end, timezone.now())
    open_at_end = WorkOrder.objects.filter(site_id__in=site_ids, created_at__lt=as_of).filter(
        Q(status__in=OPEN) | Q(completed_at__gte=as_of))
    open_at_end = open_at_end.exclude(status="cancelled")
    backlog = open_at_end.count()
    overdue = open_at_end.filter(due_at__lt=as_of).count()

    headcount = Team.objects.filter(site_id__in=site_ids).aggregate(n=Sum("headcount"))["n"] or 0
    staffed = headcount * STAFFED_HOURS_PER_PERSON * days
    scheduled = sum(s.scheduled_hours_per_day for s in sites) * days
    downtime = sum(_overlap_hours(start, end, d.started_at, d.ended_at or end)
                   for d in Downtime.objects.filter(site_id__in=site_ids, started_at__lt=end)
                   .filter(Q(ended_at__isnull=True) | Q(ended_at__gt=start)))
    return {
        "completed": len(done),
        "on_time_rate": round(on_time / len(done), 4) if done else None,
        "throughput_units": sum(w["units_done"] for w in done),
        "avg_cycle_hours": round(mean(cycles), 2) if cycles else None,
        "estimate_accuracy": round(actual / estimated, 3) if estimated else None,
        "labor_utilization": round(actual / staffed, 3) if staffed else None,
        "availability": round(max(0.0, 1 - downtime / scheduled), 4) if scheduled else None,
        "downtime_hours": round(downtime, 2),
        "backlog_open": backlog,
        "overdue_open": overdue,
    }


def day_bounds(day: dt.date):
    start = dt.datetime.combine(day, dt.time(), tzinfo=dt.timezone.utc)
    return start, start + dt.timedelta(days=1)


def daily_series(sites, first: dt.date, last: dt.date) -> list:
    out, day = [], first
    while day <= last:
        out.append({"date": day.isoformat(), **compute(sites, *day_bounds(day))})
        day += dt.timedelta(days=1)
    return out


def alerts(site, metrics: dict) -> list:
    """Targets a site missed in the period."""
    found = []
    if metrics["on_time_rate"] is not None and metrics["on_time_rate"] < site.on_time_target:
        found.append({"kpi": "on_time_rate", "value": metrics["on_time_rate"], "target": site.on_time_target})
    if metrics["availability"] is not None and metrics["availability"] < site.availability_target:
        found.append({"kpi": "availability", "value": metrics["availability"], "target": site.availability_target})
    return found
