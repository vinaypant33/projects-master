from django.test import Client

from .base import PASSWORD, ApiTestCase


class AuthTests(ApiTestCase):
    def test_login_requires_csrf_and_returns_role_and_sites(self):
        c = Client(enforce_csrf_checks=True)
        body = '{"username": "operator", "password": "%s"}' % PASSWORD
        self.assertEqual(c.post("/api/auth/login", body, content_type="application/json").status_code, 403)
        token = c.get("/api/auth/csrf").json()["csrf_token"]
        r = c.post("/api/auth/login", body, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user"]["role"], "operator")
        self.assertEqual([s["code"] for s in r.json()["sites"]], ["PUN"])
        # the token rotates at login; the old one no longer works for writes
        stale = c.post("/api/auth/logout", content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(stale.status_code, 403)
        fresh = c.post("/api/auth/logout", content_type="application/json", HTTP_X_CSRFTOKEN=r.json()["csrf_token"])
        self.assertEqual(fresh.status_code, 200)

    def test_bad_login_and_anonymous(self):
        self.assertEqual(self.post("/auth/login", {"username": "operator", "password": "x"}).status_code, 401)
        self.assertEqual(self.get("/work-orders").status_code, 401)

    def test_roles_are_cumulative(self):
        perms = {r: set(self.as_(r).get("/auth/me").json()["permissions"]) for r in ("operator", "supervisor", "manager", "admin")}
        self.assertTrue(perms["operator"] < perms["supervisor"] < perms["manager"] < perms["admin"])
        self.assertIn("operations.view_all_sites", perms["manager"])
        self.assertEqual(self.as_("manager").get("/auth/me").json()["user"]["role"], "manager")


class ScopingTests(ApiTestCase):
    def test_site_scoping(self):
        wo_a, wo_b = self.make_wo(self.a), self.make_wo(self.b)
        self.as_("operator")
        self.assertEqual([w["id"] for w in self.get("/work-orders").json()["items"]], [wo_a.id])
        self.assertEqual(self.get(f"/work-orders/{wo_b.id}").status_code, 404)
        self.as_("manager")
        self.assertEqual(self.get("/work-orders").json()["total"], 2)
        self.assertEqual(len(self.get("/sites").json()["items"]), 2)

    def test_supervisor_cannot_plan_for_another_site(self):
        r = self.as_("supervisor").post("/work-orders", {
            "site": self.b.id, "title": "Inbound trucks", "kind": "receiving", "priority": 2,
            "planned_start": "2026-03-02T08:00:00Z", "due_at": "2026-03-02T12:00:00Z", "estimated_hours": "3"})
        self.assertEqual(r.status_code, 403)
