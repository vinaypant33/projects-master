from operations.models import WorkOrder

from .base import ApiTestCase

NEW = {"title": "Wave 14 picking", "kind": "picking", "priority": 3, "planned_start": "2026-03-02T08:00:00Z",
       "due_at": "2026-03-02T12:00:00Z", "estimated_hours": "4", "units_planned": 900}


class WorkOrderApiTests(ApiTestCase):
    def test_create_validates(self):
        self.as_("supervisor")
        r = self.post("/work-orders", {**NEW, "site": self.a.id, "due_at": "2026-03-02T07:00:00Z",
                                       "estimated_hours": "0", "kind": "dancing"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(set(r.json()["fields"]), {"kind", "estimated_hours", "due_at"})
        r = self.post("/work-orders", {**NEW, "site": self.a.id, "due_at": "2026-03-02T07:00:00Z"})
        self.assertEqual(r.json()["fields"], {"due_at": ["Due date must be after the planned start."]})
        r = self.post("/work-orders", {**NEW, "site": self.a.id, "team": self.team_b.id})
        self.assertEqual(r.json()["fields"], {"team": ["Team belongs to another site."]})
        r = self.post("/work-orders", {**NEW, "site": self.a.id, "team": self.team_a.id})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["events"][0]["action"], "created")

    def test_operator_cannot_create_or_replan(self):
        wo = self.make_wo()
        self.as_("operator")
        self.assertEqual(self.post("/work-orders", {**NEW, "site": self.a.id}).status_code, 403)
        self.assertEqual(self.patch(f"/work-orders/{wo.id}", {"title": "mine now"}).status_code, 403)
        self.assertEqual(self.patch(f"/work-orders/{wo.id}", {"assignee": self.users["operator"].id}).status_code, 403)

    def test_supervisor_replans_and_assigns(self):
        wo = self.make_wo()
        r = self.as_("supervisor").patch(f"/work-orders/{wo.id}", {"priority": 4, "assignee": self.users["operator"].id})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["priority_label"], r.json()["assignee"]["name"]), ("critical", "Operator"))
        self.assertEqual(self.patch(f"/work-orders/{wo.id}", {"status": "done"}).status_code, 422)

    def test_filters_and_ordering(self):
        self.make_wo(priority=4, title="Urgent inspection", kind="inspection")
        self.make_wo(priority=1, hours_ago_due=2)                      # overdue
        self.make_wo(status="done", priority=2, completed_at=self.make_wo(status="cancelled").due_at)
        self.as_("supervisor")
        items = self.get("/work-orders?ordering=-priority").json()["items"]
        self.assertEqual([w["priority"] for w in items], [4, 2, 2, 1])
        self.assertEqual(self.get("/work-orders?status=planned,blocked").json()["total"], 2)
        self.assertEqual(self.get("/work-orders?late=1").json()["total"], 1)
        self.assertEqual(self.get("/work-orders?q=inspection").json()["items"][0]["kind"], "inspection")
        self.assertEqual(len(self.get("/work-orders?per_page=3&page=2").json()["items"]), 1)
        self.assertEqual(self.get("/work-orders?ordering=password").status_code, 422)


class TransitionTests(ApiTestCase):
    def go(self, wo, action, **extra):
        return self.post(f"/work-orders/{wo.id}/transition", {"action": action, **extra})

    def test_happy_path_and_event_log(self):
        wo = self.make_wo()
        self.as_("operator")
        r = self.go(wo, "start")
        self.assertEqual((r.json()["status"], r.json()["assignee"]["name"]), ("in_progress", "Operator"))
        self.assertEqual(self.go(wo, "block").status_code, 422)            # needs a note
        self.assertEqual(self.go(wo, "block", note="Scanner broken").json()["status"], "blocked")
        self.assertEqual(self.go(wo, "unblock").json()["actions"], ["block", "complete"])
        self.assertEqual(self.go(wo, "complete").status_code, 422)          # needs hours
        done = self.go(wo, "complete", actual_hours="3.5").json()
        self.assertEqual((done["status"], done["units_done"], done["actual_hours"]), ("done", 100, 3.5))
        self.assertEqual([e["action"] for e in done["events"]], ["start", "block", "unblock", "complete"])
        self.assertEqual(self.go(wo, "start").status_code, 409)

    def test_operators_only_move_their_own_work(self):
        wo = self.make_wo(assignee=self.users["operator2"])
        self.as_("operator")
        self.assertEqual(self.get(f"/work-orders/{wo.id}").json()["actions"], [])
        self.assertEqual(self.go(wo, "start").status_code, 403)

    def test_cancel_and_reopen_are_supervisor_actions(self):
        wo = self.make_wo()
        self.as_("operator")
        self.assertEqual(self.go(wo, "cancel", note="duplicate").status_code, 403)
        self.as_("supervisor")
        self.assertEqual(self.go(wo, "cancel", note="duplicate").json()["status"], "cancelled")
        done = self.make_wo(status="done", completed_at=wo.due_at)
        self.assertEqual(self.go(done, "reopen").json()["status"], "in_progress")
        self.assertIsNone(WorkOrder.objects.get(pk=done.pk).completed_at)


class LegacyDataTests(ApiTestCase):
    def test_done_without_completion_time_does_not_break_the_list(self):
        # rows edited in Django admin can be "done" with no completed_at
        self.make_wo(status="done")
        r = self.as_("supervisor").get("/work-orders")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["items"][0]["is_late"])
