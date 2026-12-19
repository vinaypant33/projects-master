from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .. import serializers, workflow
from ..access import can_see_site, visible_sites
from ..forms import TransitionForm, WorkOrderForm, WorkOrderUpdateForm
from ..http import ApiError, api_view, form_or_error, json_body
from ..models import WorkOrder, WorkOrderEvent

ORDERING = {"due_at", "-due_at", "priority", "-priority", "created_at", "-created_at", "status", "planned_start"}


def scoped(user):
    return WorkOrder.objects.filter(site__in=visible_sites(user)).select_related("site", "team", "assignee", "created_by")


def get_work_order(user, pk) -> WorkOrder:
    return get_object_or_404(scoped(user), pk=pk)


def _int(value, name, lo=1, hi=10**9):
    try:
        v = int(value)
    except (TypeError, ValueError):
        raise ApiError(422, f"{name} must be a number.")
    if not lo <= v <= hi:
        raise ApiError(422, f"{name} must be between {lo} and {hi}.")
    return v


@api_view(methods=("GET", "POST"), perm={"GET": "operations.view_workorder", "POST": "operations.add_workorder"})
def collection(request):
    if request.method == "POST":
        return create(request)
    qs, a = scoped(request.user), request.GET
    if a.get("site"):
        qs = qs.filter(site_id=_int(a["site"], "site"))
    for key in ("status", "kind"):
        if a.get(key):
            qs = qs.filter(**{f"{key}__in": a[key].split(",")})
    if a.get("priority"):
        qs = qs.filter(priority__gte=_int(a["priority"], "priority", 1, 4))
    if a.get("assignee") == "me":
        qs = qs.filter(assignee=request.user)
    elif a.get("assignee") == "none":
        qs = qs.filter(assignee__isnull=True)
    if a.get("late") in ("1", "true"):
        qs = qs.filter(Q(status__in=["planned", "in_progress", "blocked"], due_at__lt=timezone.now()))
    if a.get("q"):
        qs = qs.filter(title__icontains=a["q"])
    for key, lookup in (("due_from", "due_at__gte"), ("due_to", "due_at__lt")):
        if a.get(key):
            value = parse_datetime(a[key])
            if value is None:
                raise ApiError(422, f"{key} must be an ISO date-time.")
            qs = qs.filter(**{lookup: value})
    ordering = a.get("ordering", "due_at")
    if ordering not in ORDERING:
        raise ApiError(422, f"Cannot order by {ordering}.")
    qs = qs.order_by(ordering, "id")
    page, per_page = _int(a.get("page", 1), "page"), _int(a.get("per_page", 25), "per_page", 1, 200)
    total = qs.count()
    items = [serializers.work_order(w) for w in qs[(page - 1) * per_page: page * per_page]]
    return {"items": items, "total": total, "page": page, "per_page": per_page, "pages": max(1, -(-total // per_page))}


def create(request):
    form = WorkOrderForm(json_body(request))
    data = form_or_error(form)
    if not can_see_site(request.user, data["site"].id):
        raise ApiError(403, "You cannot plan work for that site.")
    if data.get("assignee") and not request.user.has_perm("operations.assign_workorder"):
        raise ApiError(403, "You cannot assign work orders.")
    wo = form.save(commit=False)
    wo.created_by = request.user
    wo.full_clean()
    wo.save()
    WorkOrderEvent.objects.create(work_order=wo, actor=request.user, action="created", to_status=wo.status)
    return serializers.work_order(wo, events=True), 201


@api_view(methods=("GET", "PATCH"), perm={"GET": "operations.view_workorder", "PATCH": "operations.change_workorder"})
def detail(request, pk):
    wo = get_work_order(request.user, pk)
    if request.method == "GET":
        return {**serializers.work_order(wo, events=True), "actions": workflow.available_actions(wo, request.user)}
    data = json_body(request)
    if "assignee" in data and not request.user.has_perm("operations.assign_workorder"):
        raise ApiError(403, "You cannot assign work orders.")
    planning = set(data) - {"assignee"}
    if planning and not request.user.has_perm("operations.add_workorder"):
        raise ApiError(403, "Only supervisors can re-plan work orders.")
    if wo.status in (WorkOrder.Status.DONE, WorkOrder.Status.CANCELLED):
        raise ApiError(409, f"A {wo.status} work order cannot be changed.")
    unknown = set(data) - set(WorkOrderUpdateForm.Meta.fields)
    if unknown:
        raise ApiError(422, "Unknown fields.", {k: ["Unknown field."] for k in sorted(unknown)})
    current = {f: getattr(wo, f + "_id") if f in ("team", "assignee") else getattr(wo, f)
               for f in WorkOrderUpdateForm.Meta.fields}
    form = WorkOrderUpdateForm({**current, **data}, instance=wo)
    form_or_error(form)
    wo = form.save(commit=False)
    wo.full_clean()
    wo.save()
    WorkOrderEvent.objects.create(work_order=wo, actor=request.user, action="updated",
                                  note=", ".join(sorted(data)))
    return serializers.work_order(wo, events=True)


@api_view(methods=("POST",), perm="operations.change_workorder")
def transition(request, pk):
    wo = get_work_order(request.user, pk)
    data = form_or_error(TransitionForm(json_body(request)))
    wo = workflow.apply(wo, request.user, data["action"], data.get("note") or "", data.get("actual_hours"),
                        data.get("units_done"))
    wo = get_work_order(request.user, wo.pk)
    return {**serializers.work_order(wo, events=True), "actions": workflow.available_actions(wo, request.user)}
