from io import StringIO

from django.core.management import call_command
from django.db.models import F
from django.test import TestCase

from operations.models import KpiSnapshot, Site, WorkOrder


class SeedTests(TestCase):
    def test_seed_demo_creates_consistent_data(self):
        out = StringIO()
        call_command("seed_demo", days=7, stdout=out)
        self.assertIn("created 4 sites, 6 users", out.getvalue())
        self.assertEqual(KpiSnapshot.objects.count(), 4 * 7)
        done = WorkOrder.objects.filter(status="done")
        self.assertTrue(done.exists())
        self.assertFalse(done.filter(completed_at__isnull=True).exists())
        self.assertFalse(done.filter(started_at__gt=F("completed_at")).exists())
        call_command("seed_demo", days=7, stdout=out)          # second run does nothing
        self.assertEqual(Site.objects.count(), 4)
