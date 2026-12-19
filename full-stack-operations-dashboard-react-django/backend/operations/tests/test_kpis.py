import datetime as dt
from io import StringIO

from django.core.management import call_command
from django.utils import timezone

from operations import kpis
from operations.models import Downtime, KpiSnapshot

from .base import ApiTestCase


class KpiTests(ApiTestCase):
    def setUp(self):
        self.day = timezone.now().date() - dt.timedelta(days=1)
        self.start, self.end = kpis.day_bounds(self.day)
        t = self.start + dt.timedelta(hours=8)
        h = dt.timedelta(hours=1)
        # two on time, one late; 1 h, 2 h and 3 h cycles
        self.make_wo(status="done", started_at=t, completed_at=t + 1 * h, due_at=t + 2 * h, actual_hours=4,
                     estimated_hours=4, units_done=100, planned_start=t)
        self.make_wo(status="done", started_at=t, completed_at=t + 2 * h, due_at=t + 2 * h, actual_hours=6,
                     estimated_hours=4, units_done=50, planned_start=t)
        self.make_wo(status="done", started_at=t, completed_at=t + 3 * h, due_at=t + 2 * h, actual_hours=6,
                     estimated_hours=4, units_done=50, planned_start=t)
        self.make_wo(status="planned", due_at=t, planned_start=t - h, created_at=t - h)       # overdue open
        self.make_wo(status="done", started_at=t, completed_at=t + h, due_at=t + 2 * h,      # other site
                     site=self.b, actual_hours=1, estimated_hours=1, planned_start=t)
        Downtime.objects.create(site=self.a, asset="Sorter 1", reason="breakdown", started_at=t, ended_at=t + 4 * h)

    def test_site_kpis(self):
        m = kpis.compute([self.a], self.start, self.end)
        self.assertEqual(m["completed"], 3)
        self.assertAlmostEqual(m["on_time_rate"], 0.6667)
        self.assertEqual(m["throughput_units"], 200)
        self.assertEqual(m["avg_cycle_hours"], 2.0)
        self.assertEqual(m["estimate_accuracy"], round(16 / 12, 3))
        self.assertEqual(m["labor_utilization"], 0.5)        # 16 h booked / (4 people x 8 h)
        self.assertEqual(m["availability"], 0.75)            # 4 h down of 16 scheduled
        self.assertEqual((m["backlog_open"], m["overdue_open"]), (1, 1))

    def test_overview_endpoint_scoping_and_alerts(self):
        r = self.as_("supervisor").get("/kpis/overview?days=2").json()   # 4 h down of 32 h scheduled
        self.assertEqual([s["site"]["code"] for s in r["sites"]], ["PUN"])
        self.assertEqual(r["current"]["completed"], 3)
        self.assertEqual({a["kpi"] for a in r["sites"][0]["alerts"]}, {"on_time_rate", "availability"})
        yesterday = next(d for d in r["daily"] if d["date"] == self.day.isoformat())
        self.assertEqual((yesterday["completed"], yesterday["on_time"]), (3, 2))
        manager = self.as_("manager").get("/kpis/overview?days=7").json()
        self.assertEqual(manager["current"]["completed"], 4)
        self.assertEqual(self.get("/kpis/overview?days=0").status_code, 422)

    def test_snapshots_feed_the_daily_series(self):
        out = StringIO()
        call_command("compute_kpis", days=2, stdout=out)
        self.assertIn("wrote 4 snapshots", out.getvalue())
        self.assertEqual(KpiSnapshot.objects.get(site=self.a, date=self.day).metrics["completed"], 3)
        call_command("compute_kpis", days=2, stdout=StringIO())        # idempotent
        self.assertEqual(KpiSnapshot.objects.count(), 4)
        r = self.as_("manager").get("/kpis/overview?days=3").json()
        yesterday = next(d for d in r["daily"] if d["date"] == self.day.isoformat())
        self.assertEqual((yesterday["source"], yesterday["completed"]), ("snapshot", 4))

    def test_targets_require_permission(self):
        self.assertEqual(self.as_("supervisor").patch(f"/sites/{self.a.id}/targets", {"on_time_target": 0.8}).status_code, 403)
        self.as_("manager")
        self.assertEqual(self.patch(f"/sites/{self.a.id}/targets", {"on_time_target": 1.5}).status_code, 422)
        self.assertEqual(self.patch(f"/sites/{self.a.id}/targets", {"on_time_target": 0.6}).json()["on_time_target"], 0.6)
        r = self.get("/kpis/overview?days=2").json()
        pune = next(x for x in r["sites"] if x["site"]["code"] == "PUN")   # manager sees BLR first
        self.assertEqual({a["kpi"] for a in pune["alerts"]}, {"availability"})


class TodayTests(ApiTestCase):
    def test_work_due_later_today_is_not_overdue(self):
        now = timezone.now()
        self.make_wo(status="planned", due_at=now + dt.timedelta(minutes=30), planned_start=now - dt.timedelta(hours=1),
                     created_at=now - dt.timedelta(hours=2))
        self.make_wo(status="planned", due_at=now - dt.timedelta(minutes=30), planned_start=now - dt.timedelta(hours=3),
                     created_at=now - dt.timedelta(hours=4))
        start, end = kpis.day_bounds(now.date())
        m = kpis.compute([self.a], start, end)
        self.assertEqual((m["backlog_open"], m["overdue_open"]), (2, 1))
