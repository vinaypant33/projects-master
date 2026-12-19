"""Write daily KPI snapshots (run nightly from cron / a scheduler).

    python manage.py compute_kpis --days 7
"""
import datetime as dt

from django.core.management.base import BaseCommand
from django.utils import timezone

from operations import kpis
from operations.models import KpiSnapshot, Site


class Command(BaseCommand):
    help = "Compute and store daily KPI snapshots for every site."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=1, help="how many past days (yesterday backwards)")

    def handle(self, *args, days, **opts):
        yesterday = timezone.now().date() - dt.timedelta(days=1)
        written = 0
        for site in Site.objects.all():
            for k in range(days):
                day = yesterday - dt.timedelta(days=k)
                KpiSnapshot.objects.update_or_create(site=site, date=day,
                                                     defaults={"metrics": kpis.compute([site], *kpis.day_bounds(day))})
                written += 1
        self.stdout.write(f"wrote {written} snapshots")
