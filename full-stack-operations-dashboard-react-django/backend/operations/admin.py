from django.contrib import admin

from .models import Downtime, KpiSnapshot, Membership, Site, Team, WorkOrder, WorkOrderEvent


class TeamInline(admin.TabularInline):
    model = Team
    extra = 0


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "region", "on_time_target", "availability_target")
    inlines = [TeamInline]


class EventInline(admin.TabularInline):
    model = WorkOrderEvent
    extra = 0
    readonly_fields = ("actor", "action", "from_status", "to_status", "note", "at")


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "site", "kind", "status", "priority", "due_at", "assignee")
    list_filter = ("site", "kind", "status", "priority")
    search_fields = ("title",)
    inlines = [EventInline]


admin.site.register(Membership)
admin.site.register(Downtime)
admin.site.register(KpiSnapshot)
