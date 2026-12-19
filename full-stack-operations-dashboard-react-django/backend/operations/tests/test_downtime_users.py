from .base import PASSWORD, ApiTestCase


class DowntimeTests(ApiTestCase):
    def test_report_and_close(self):
        self.as_("operator")
        r = self.post("/downtime", {"site": self.a.id, "asset": "Conveyor 2", "reason": "breakdown",
                                    "started_at": "2026-03-02T08:00:00Z"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["open"])
        did = r.json()["id"]
        self.assertEqual(self.post(f"/downtime/{did}/close").status_code, 403)       # operators report, supervisors close
        self.assertEqual(self.post("/downtime", {"site": self.b.id, "asset": "x", "reason": "other",
                                                 "started_at": "2026-03-02T08:00:00Z"}).status_code, 403)
        self.as_("supervisor")
        bad = self.post(f"/downtime/{did}/close", {"ended_at": "2026-03-02T07:00:00Z"})
        self.assertEqual(bad.json()["fields"], {"ended_at": ["End must be after start."]})
        done = self.post(f"/downtime/{did}/close", {"ended_at": "2026-03-02T09:30:00Z"}).json()
        self.assertEqual((done["open"], done["hours"]), (False, 1.5))
        self.assertEqual(self.post(f"/downtime/{did}/close").status_code, 409)
        self.assertEqual(len(self.get("/downtime?open=1").json()["items"]), 0)


class UserAdminTests(ApiTestCase):
    def test_only_admins_manage_users(self):
        self.assertEqual(self.as_("manager").get("/users").status_code, 403)
        self.assertEqual(len(self.as_("admin").get("/users").json()["items"]), 5)

    def test_create_user_with_role_and_sites(self):
        self.as_("admin")
        weak = self.post("/users", {"username": "neha", "password": "password", "role": "operator"})
        self.assertEqual(weak.status_code, 422)
        self.assertIn("password", weak.json()["fields"])
        bad = self.post("/users", {"username": "neha", "password": "long-unique-pass-42", "role": "boss", "sites": ["XXX"]})
        self.assertEqual(set(bad.json()["fields"]), {"role", "sites"})
        ok = self.post("/users", {"username": "neha", "password": "long-unique-pass-42", "role": "operator", "sites": ["BLR"]})
        self.assertEqual((ok.status_code, ok.json()["role"], ok.json()["sites"]), (201, "operator", ["BLR"]))
        self.assertTrue(self.client.login(username="neha", password="long-unique-pass-42"))
        self.assertEqual([s["code"] for s in self.get("/auth/me").json()["sites"]], ["BLR"])

    def test_promote_move_and_deactivate(self):
        self.as_("admin")
        op = self.users["operator"]
        r = self.patch(f"/users/{op.id}", {"role": "supervisor", "sites": ["PUN", "BLR"]}).json()
        self.assertEqual((r["role"], r["sites"]), ("supervisor", ["BLR", "PUN"]))
        self.assertEqual(self.patch(f"/users/{op.id}", {"is_active": False}).json()["is_active"], False)
        self.assertFalse(self.client.login(username="operator", password=PASSWORD))
        self.as_("admin")
        self.assertEqual(self.patch(f"/users/{self.users['admin'].id}", {"is_active": False}).status_code, 409)
