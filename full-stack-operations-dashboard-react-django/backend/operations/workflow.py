"""Work order state machine.

    planned --start--> in_progress --complete--> done --reopen--> in_progress
                         |   ^
                     block   unblock
                         v   |
                        blocked
    planned / in_progress / blocked --cancel--> cancelled

* ``block`` and ``cancel`` need a note (why), ``complete`` needs actual hours.
* Operators may only move work that is assigned to them or unassigned;
  starting unassigned work assigns it to them.
* ``cancel`` and ``reopen`` are supervisor actions (``add_workorder``).
"""
from django.db import transaction
from django.utils import timezone

from .http import ApiError
from .models import WorkOrder, WorkOrderEvent

S = WorkOrder.Status
TRANSITIONS = {
    "start": ({S.PLANNED}, S.IN_PROGRESS),
    "block": ({S.IN_PROGRESS}, S.BLOCKED),
    "unblock": ({S.BLOCKED}, S.IN_PROGRESS),
    "complete": ({S.IN_PROGRESS}, S.DONE),
    "cancel": ({S.PLANNED, S.IN_PROGRESS, S.BLOCKED}, S.CANCELLED),
    "reopen": ({S.DONE}, S.IN_PROGRESS),
}
SUPERVISOR_ACTIONS = {"cancel", "reopen"}


def available_actions(wo: WorkOrder, user) -> list:
    supervisor = user.has_perm("operations.add_workorder")
    if not supervisor and wo.assignee_id not in (None, user.id):
        return []
    return [a for a, (sources, _) in TRANSITIONS.items()
            if wo.status in sources and (supervisor or a not in SUPERVISOR_ACTIONS)]


def apply(wo: WorkOrder, user, action: str, note: str = "", actual_hours=None, units_done=None) -> WorkOrder:
    with transaction.atomic():
        wo = WorkOrder.objects.select_for_update().get(pk=wo.pk)
        sources, target = TRANSITIONS[action]
        if wo.status not in sources:
            raise ApiError(409, f"Cannot {action} a work order that is {wo.status.replace('_', ' ')}.")
        if action not in available_actions(wo, user):
            raise ApiError(403, "This work order is assigned to someone else." if action not in SUPERVISOR_ACTIONS
                           else f"Only supervisors can {action} work orders.")
        if action in ("block", "cancel") and not note:
            raise ApiError(422, "Please say why.", {"note": [f"A note is required to {action}."]})
        now = timezone.now()
        before = wo.status
        if action == "start":
            wo.started_at = wo.started_at or now
            if wo.assignee_id is None:
                wo.assignee = user
        elif action == "complete":
            if actual_hours is None:
                raise ApiError(422, "Please enter the hours worked.", {"actual_hours": ["Required to complete."]})
            wo.actual_hours = actual_hours
            wo.units_done = units_done if units_done is not None else wo.units_planned
            wo.completed_at = now
        elif action == "reopen":
            wo.completed_at = None
        wo.status = target
        wo.save()
        WorkOrderEvent.objects.create(work_order=wo, actor=user, action=action, from_status=before,
                                      to_status=target, note=note, at=now)
    return wo
