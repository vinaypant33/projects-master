"""Synthetic demo data: four sites with different habits, 90 days of work
orders and downtime, users for every role, then daily KPI snapshots.

    python manage.py seed_demo --days 90

Demo accounts (local development only), password ``ops-demo-pass-1``:
    admin, manager, sup_pun, sup_blr, op_pun, op_blr
"""
import datetime as dt
import random
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from operations.models import Downtime, Membership, Site, Team, WorkOrder, WorkOrderEvent

PASSWORD = "ops-demo-pass-1"
# code, name, region, late-prone factor, breakdowns per week
SITES = [("PUN", "Pune DC", "West", 0.9, 0.5), ("BLR", "Bengaluru DC", "South", 1.25, 1.5),
         ("DEL", "Delhi Hub", "North", 1.0, 0.8), ("MUM", "Mumbai Port", "West", 1.1, 2.5)]
KINDS = {"picking": (2, 6, 400, 1500), "packing": (2, 5, 300, 1200), "receiving": (1, 4, 50, 400),
         "maintenance": (1, 6, 0, 0), "inspection": (1, 2, 0, 0)}
ASSETS = ["Conveyor 1", "Conveyor 2", "Sorter", "Forklift 3", "Dock door 4", "Shrink wrapper"]


class Command(BaseCommand):
    help = "Create demo sites, users, work orders and downtime."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90)
        parser.add_argument("--seed", type=int, default=5)

    @transaction.atomic
    def handle(self, *args, days, seed, **opts):
        if Site.objects.exists():
            self.stdout.write("database already has sites; skipping")
            return
        rng = random.Random(seed)
        sites = {}
        for code, name, region, *_ in SITES:
            site = Site.objects.create(code=code, name=name, region=region)
            for team, size in (("Pickers", 8), ("Packers", 6), ("Inbound", 4), ("Maintenance", 2)):
                Team.objects.create(site=site, name=team, headcount=size)
            sites[code] = site
        users = {}
        for username, role, codes in (("admin", "admin", []), ("manager", "manager", []),
                                      ("sup_pun", "supervisor", ["PUN"]), ("sup_blr", "supervisor", ["BLR"]),
                                      ("op_pun", "operator", ["PUN"]), ("op_blr", "operator", ["BLR"])):
            u = User.objects.create_user(username, f"{username}@ops.example.com", PASSWORD,
                                         first_name=username.split("_")[0].title())
            u.groups.add(Group.objects.get(name=role))
            for c in codes:
                Membership.objects.create(user=u, site=sites[c])
            users[username] = u

        now = timezone.now().replace(minute=0, second=0, microsecond=0)
        start = now - dt.timedelta(days=days)
        created = 0
        for code, _, _, late_factor, breakdowns in SITES:
            site = sites[code]
            teams = {t.name: t for t in site.teams.all()}
            day = start
            while day < now + dt.timedelta(days=1):   # include tomorrow's plan, so there is open work
                weekend = day.weekday() >= 5
                for _ in range(rng.randint(2, 5) if weekend else rng.randint(6, 12)):
                    kind = rng.choices(list(KINDS), [0.35, 0.3, 0.2, 0.08, 0.07])[0]
                    lo_h, hi_h, lo_u, hi_u = KINDS[kind]
                    est = round(rng.uniform(lo_h, hi_h), 1)
                    planned = day + dt.timedelta(hours=rng.randint(6, 18))
                    due = planned + dt.timedelta(hours=est * rng.uniform(1.3, 2.0))
                    team = teams["Maintenance" if kind in ("maintenance", "inspection") else
                                 "Inbound" if kind == "receiving" else "Pickers" if kind == "picking" else "Packers"]
                    wo = WorkOrder(site=site, team=team, kind=kind, title=f"{kind.title()} {planned:%d %b %H:00}",
                                   priority=rng.choices([1, 2, 3, 4], [0.2, 0.5, 0.22, 0.08])[0],
                                   planned_start=planned, due_at=due, estimated_hours=Decimal(str(est)),
                                   units_planned=rng.randint(lo_u, hi_u) if hi_u else 0,
                                   created_by=users["manager"], created_at=planned - dt.timedelta(hours=12))
                    # how the work actually went
                    delay = rng.expovariate(1 / (0.6 * late_factor))
                    duration = est * rng.lognormvariate(0, 0.25) * late_factor
                    started = planned + dt.timedelta(hours=delay)
                    finished = started + dt.timedelta(hours=duration)
                    if rng.random() < 0.02:
                        wo.status = "cancelled"
                    elif finished <= now:
                        wo.status, wo.started_at, wo.completed_at = "done", started, finished
                        wo.actual_hours = Decimal(str(round(duration, 2)))
                        wo.units_done = int(wo.units_planned * rng.uniform(0.95, 1.0))
                    elif started <= now:
                        wo.status, wo.started_at = ("blocked" if rng.random() < 0.15 else "in_progress"), started
                    wo.save()
                    WorkOrderEvent.objects.create(work_order=wo, actor=users["manager"], action="created",
                                                  to_status="planned", at=wo.created_at)
                    created += 1
                if rng.random() < breakdowns / 7 and day < now:
                    begin = day + dt.timedelta(hours=rng.randint(6, 20))
                    Downtime.objects.create(site=site, asset=rng.choice(ASSETS), reason="breakdown",
                                            started_at=begin, ended_at=begin + dt.timedelta(hours=rng.uniform(0.5, 6)),
                                            reported_by=users["manager"])
                day += dt.timedelta(days=1)
        self.stdout.write(f"created {len(sites)} sites, {len(users)} users, {created} work orders")
        call_command("compute_kpis", days=days, stdout=self.stdout)
