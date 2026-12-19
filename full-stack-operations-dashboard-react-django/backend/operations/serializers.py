"""Model -> JSON dicts."""
from django.utils import timezone


def user_ref(user):
    if user is None:
        return None
    return {"id": user.id, "name": user.get_full_name() or user.username}


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def work_order(wo, events: bool = False) -> dict:
    data = {
        "id": wo.id, "title": wo.title, "kind": wo.kind, "status": wo.status, "priority": wo.priority,
        "priority_label": wo.get_priority_display().lower(),
        "site": {"id": wo.site_id, "code": wo.site.code},
        "team": {"id": wo.team_id, "name": wo.team.name} if wo.team_id else None,
        "assignee": user_ref(wo.assignee), "created_by": user_ref(wo.created_by),
        "planned_start": iso(wo.planned_start), "due_at": iso(wo.due_at),
        "started_at": iso(wo.started_at), "completed_at": iso(wo.completed_at),
        "estimated_hours": float(wo.estimated_hours),
        "actual_hours": float(wo.actual_hours) if wo.actual_hours is not None else None,
        "units_planned": wo.units_planned, "units_done": wo.units_done,
        "is_late": wo.is_late, "created_at": iso(wo.created_at), "updated_at": iso(wo.updated_at),
    }
    if events:
        data["events"] = [{"action": e.action, "from": e.from_status, "to": e.to_status, "note": e.note,
                           "actor": user_ref(e.actor), "at": iso(e.at)} for e in wo.events.all()]
    return data


def now_iso():
    return iso(timezone.now())
