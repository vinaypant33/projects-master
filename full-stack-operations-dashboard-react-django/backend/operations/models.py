"""Operations domain: sites, teams, work orders, downtime.

A work order is a unit of planned work at a site (picking a wave of orders,
packing, a maintenance job, an inspection). The dashboard's KPIs are all
computed from work orders and downtime events.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Site(models.Model):
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=100)
    region = models.CharField(max_length=50)
    # targets the KPI views compare against
    on_time_target = models.FloatField(default=0.9)
    availability_target = models.FloatField(default=0.95)
    scheduled_hours_per_day = models.FloatField(default=16.0)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class Team(models.Model):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="teams")
    name = models.CharField(max_length=60)
    headcount = models.PositiveIntegerField(default=5)

    class Meta:
        ordering = ["site__code", "name"]
        unique_together = [("site", "name")]

    def __str__(self):
        return f"{self.site.code} / {self.name}"


class Membership(models.Model):
    """Which sites a user works at. Operators and supervisors only see their sites."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="members")

    class Meta:
        unique_together = [("user", "site")]


class WorkOrder(models.Model):
    class Kind(models.TextChoices):
        PICKING = "picking"
        PACKING = "packing"
        RECEIVING = "receiving"
        MAINTENANCE = "maintenance"
        INSPECTION = "inspection"

    class Status(models.TextChoices):
        PLANNED = "planned"
        IN_PROGRESS = "in_progress"
        BLOCKED = "blocked"
        DONE = "done"
        CANCELLED = "cancelled"

    class Priority(models.IntegerChoices):
        LOW = 1
        NORMAL = 2
        HIGH = 3
        CRITICAL = 4

    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="work_orders")
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="work_orders")
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    priority = models.IntegerField(choices=Priority.choices, default=Priority.NORMAL)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="assigned_work_orders")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                   related_name="created_work_orders")
    planned_start = models.DateTimeField()
    due_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    estimated_hours = models.DecimalField(max_digits=6, decimal_places=2)
    actual_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    units_planned = models.PositiveIntegerField(default=0)
    units_done = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_at", "-priority"]
        indexes = [models.Index(fields=["site", "status"]), models.Index(fields=["completed_at"])]
        permissions = [
            ("assign_workorder", "Can assign work orders to people and teams"),
            ("view_all_sites", "Can see every site, not only own memberships"),
            ("manage_targets", "Can change site KPI targets"),
        ]

    def clean(self):
        if self.status == self.Status.DONE and not self.completed_at:
            self.completed_at = timezone.now()
        if self.due_at and self.planned_start and self.due_at < self.planned_start:
            raise ValidationError({"due_at": "Due date must be after the planned start."})
        if self.team_id and self.team.site_id != self.site_id:
            raise ValidationError({"team": "Team belongs to another site."})

    @property
    def is_late(self) -> bool:
        if self.status == self.Status.DONE:
            # admin edits can leave a done order without a completion time: not late
            return bool(self.completed_at and self.completed_at > self.due_at)
        return self.status != self.Status.CANCELLED and timezone.now() > self.due_at

    def __str__(self):
        return f"WO-{self.pk} {self.title}"


class WorkOrderEvent(models.Model):
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=30)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20, blank=True)
    note = models.CharField(max_length=500, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "id"]


class Downtime(models.Model):
    """An asset (conveyor, forklift, sorter) out of service; feeds the availability KPI."""
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="downtime")
    asset = models.CharField(max_length=60)
    reason = models.CharField(max_length=30, choices=[("breakdown", "Breakdown"), ("planned", "Planned maintenance"),
                                                     ("no_power", "Power outage"), ("other", "Other")])
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["-started_at"]

    def clean(self):
        if self.ended_at and self.ended_at <= self.started_at:
            raise ValidationError({"ended_at": "End must be after start."})


class KpiSnapshot(models.Model):
    """Daily KPI rollup per site, written by `manage.py compute_kpis`."""
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="kpi_snapshots")
    date = models.DateField()
    metrics = models.JSONField()
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("site", "date")]
        ordering = ["site", "date"]
