import datetime as dt
import json

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.utils import timezone

from operations.models import Membership, Site, Team, WorkOrder

PASSWORD = "ops-test-password-1"


class ApiTestCase(TestCase):
    """Two sites; an operator and a supervisor at site A, a manager and an admin for everything."""

    @classmethod
    def setUpTestData(cls):
        cls.a = Site.objects.create(code="PUN", name="Pune DC", region="West")
        cls.b = Site.objects.create(code="BLR", name="Bengaluru DC", region="South")
        cls.team_a = Team.objects.create(site=cls.a, name="Pickers", headcount=4)
        cls.team_b = Team.objects.create(site=cls.b, name="Pickers", headcount=6)
        cls.users = {}
        for role in ("operator", "supervisor", "manager", "admin"):
            u = User.objects.create_user(role, f"{role}@ops.test", PASSWORD, first_name=role.title())
            u.groups.add(Group.objects.get(name=role))
            cls.users[role] = u
        cls.users["operator2"] = User.objects.create_user("operator2", "op2@ops.test", PASSWORD)
        cls.users["operator2"].groups.add(Group.objects.get(name="operator"))
        for role in ("operator", "operator2", "supervisor"):
            Membership.objects.create(user=cls.users[role], site=cls.a)

    def as_(self, role):
        self.client.force_login(self.users[role])
        return self

    def get(self, path):
        return self.client.get("/api" + path)

    def post(self, path, data=None):
        return self.client.post("/api" + path, json.dumps(data or {}), content_type="application/json")

    def patch(self, path, data):
        return self.client.patch("/api" + path, json.dumps(data), content_type="application/json")

    def make_wo(self, site=None, status="planned", hours_ago_due=-4, **kw):
        now = timezone.now()
        defaults = dict(site=site or self.a, team=self.team_a if (site or self.a) == self.a else self.team_b,
                        title="Wave picking", kind="picking", status=status, planned_start=now - dt.timedelta(hours=1),
                        due_at=now - dt.timedelta(hours=hours_ago_due), estimated_hours=4, units_planned=100,
                        created_by=self.users["supervisor"])
        defaults.update(kw)
        return WorkOrder.objects.create(**defaults)
