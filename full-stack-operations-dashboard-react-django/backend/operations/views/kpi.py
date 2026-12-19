import datetime as dt

from django.shortcuts import get_object_or_404
from django.utils import timezone

from .. import kpis
from ..access import visible_sites
from ..http import ApiError, api_view, json_body
from ..models import KpiSnapshot, Site


def _period(request):
    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        raise ApiError(422, "days must be a number.")
    if not 1 <= days <= 366:
        raise ApiError(422, "days must be between 1 and 366.")
    end_day = timezone.now().date()
    return days, end_day - dt.timedelta(days=days - 1), end_day


def _sites(request):
    sites = visible_sites(request.user)
    if request.GET.get("site"):
        sites = sites.filter(pk=request.GET["site"]) if request.GET["site"].isdigit() else sites.none()
        if not sites:
            raise ApiError(404, "Site not found.")
    return list(sites)


def _series(sites, first, last):
    """Daily totals, from stored snapshots when every site has one for that day."""
    snaps = {}
    for s in KpiSnapshot.objects.filter(site__in=sites, date__gte=first, date__lte=last):
        snaps.setdefault(s.date, []).append(s.metrics)
    out, day = [], first
    while day <= last:
        stored = snaps.get(day, [])
        if len(stored) == len(sites) and day < timezone.now().date():
            out.append({"date": day.isoformat(), "source": "snapshot",
                        "completed": sum(m["completed"] for m in stored),
                        "throughput_units": sum(m["throughput_units"] for m in stored),
                        "on_time": sum(round((m["on_time_rate"] or 0) * m["completed"]) for m in stored),
                        "downtime_hours": round(sum(m["downtime_hours"] for m in stored), 2)})
        else:
            m = kpis.compute(sites, *kpis.day_bounds(day))
            out.append({"date": day.isoformat(), "source": "live", "completed": m["completed"],
                        "throughput_units": m["throughput_units"],
                        "on_time": round((m["on_time_rate"] or 0) * m["completed"]),
                        "downtime_hours": m["downtime_hours"]})
        day += dt.timedelta(days=1)
    for d in out:
        d["on_time_rate"] = round(d["on_time"] / d["completed"], 4) if d["completed"] else None
    return out


@api_view(perm="operations.view_workorder")
def overview(request):
    days, first, last = _period(request)
    sites = _sites(request)
    start, _ = kpis.day_bounds(first)
    _, end = kpis.day_bounds(last)
    current = kpis.compute(sites, start, end)
    previous = kpis.compute(sites, start - (end - start), start)
    per_site = []
    for site in sites:
        m = kpis.compute([site], start, end)
        per_site.append({"site": {"id": site.id, "code": site.code, "name": site.name}, **m,
                         "targets": {"on_time_rate": site.on_time_target, "availability": site.availability_target},
                         "alerts": kpis.alerts(site, m)})
    return {"period": {"days": days, "from": first.isoformat(), "to": last.isoformat()},
            "current": current, "previous": previous, "sites": per_site, "daily": _series(sites, first, last)}


@api_view(perm="operations.view_site")
def sites(request):
    return {"items": [{"id": s.id, "code": s.code, "name": s.name, "region": s.region,
                       "on_time_target": s.on_time_target, "availability_target": s.availability_target,
                       "teams": [{"id": t.id, "name": t.name, "headcount": t.headcount} for t in s.teams.all()]}
                      for s in visible_sites(request.user).prefetch_related("teams")]}


@api_view(methods=("PATCH",), perm="operations.manage_targets")
def site_targets(request, pk):
    site = get_object_or_404(visible_sites(request.user), pk=pk)
    data = json_body(request)
    errors = {}
    for key in ("on_time_target", "availability_target"):
        if key in data:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                errors[key] = ["Must be a number between 0 and 1."]
            else:
                setattr(site, key, float(value))
    unknown = set(data) - {"on_time_target", "availability_target"}
    errors.update({k: ["Unknown field."] for k in unknown})
    if errors or not data:
        raise ApiError(422, "Please correct the highlighted fields.", errors or {"__all__": ["Nothing to change."]})
    site.save()
    return {"id": site.id, "on_time_target": site.on_time_target, "availability_target": site.availability_target}
