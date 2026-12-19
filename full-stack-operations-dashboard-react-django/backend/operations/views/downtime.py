from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from ..access import can_see_site, visible_sites
from ..forms import DowntimeForm
from ..http import ApiError, api_view, form_or_error, json_body
from ..models import Downtime
from ..serializers import iso, user_ref


def serialize(d: Downtime) -> dict:
    end = d.ended_at or timezone.now()
    return {"id": d.id, "site": {"id": d.site_id, "code": d.site.code}, "asset": d.asset, "reason": d.reason,
            "started_at": iso(d.started_at), "ended_at": iso(d.ended_at), "open": d.ended_at is None,
            "hours": round((end - d.started_at).total_seconds() / 3600, 2), "reported_by": user_ref(d.reported_by)}


@api_view(methods=("GET", "POST"), perm={"GET": "operations.view_downtime", "POST": "operations.add_downtime"})
def collection(request):
    if request.method == "POST":
        form = DowntimeForm(json_body(request))
        data = form_or_error(form)
        if not can_see_site(request.user, data["site"].id):
            raise ApiError(403, "You cannot report downtime for that site.")
        d = form.save(commit=False)
        d.reported_by = request.user
        d.full_clean()
        d.save()
        return serialize(d), 201
    qs = Downtime.objects.filter(site__in=visible_sites(request.user)).select_related("site", "reported_by")
    if request.GET.get("site", "").isdigit():
        qs = qs.filter(site_id=int(request.GET["site"]))
    if request.GET.get("open") in ("1", "true"):
        qs = qs.filter(ended_at__isnull=True)
    return {"items": [serialize(d) for d in qs[:200]]}


@api_view(methods=("POST",), perm="operations.change_downtime")
def close(request, pk):
    d = get_object_or_404(Downtime.objects.filter(site__in=visible_sites(request.user)), pk=pk)
    if d.ended_at:
        raise ApiError(409, "This downtime is already closed.")
    body = json_body(request)
    ended = parse_datetime(body["ended_at"]) if body.get("ended_at") else timezone.now()
    if ended is None:
        raise ApiError(422, "Please correct the highlighted fields.", {"ended_at": ["Not a valid date-time."]})
    d.ended_at = ended
    d.full_clean()
    d.save()
    return serialize(d)
