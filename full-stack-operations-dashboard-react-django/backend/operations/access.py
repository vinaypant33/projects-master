"""Roles, permissions and site scoping.

Roles are Django groups holding Django permissions, so the same rules apply in
the API and in Django admin, and an admin can fine-tune a person's access
without code changes:

    operator    view work orders and downtime at own sites, start / block / complete work, report downtime
    supervisor  + create work orders, assign them, close downtime
    manager     + see every site, change KPI targets
    admin       + manage users (Django superusers are admins too)

Operators and supervisors see only the sites they have a Membership for;
``view_all_sites`` lifts that restriction.
"""
from django.contrib.auth.models import Group, Permission

from .models import Site

ROLE_PERMISSIONS = {
    "operator": ["operations.view_workorder", "operations.change_workorder", "operations.view_site",
                 "operations.view_downtime", "operations.add_downtime"],
    "supervisor": ["operations.add_workorder", "operations.assign_workorder", "operations.change_downtime"],
    "manager": ["operations.view_all_sites", "operations.manage_targets", "operations.view_kpisnapshot"],
    "admin": ["auth.view_user", "auth.change_user", "auth.add_user"],
}
ROLE_ORDER = ["operator", "supervisor", "manager", "admin"]


def ensure_roles(**kwargs) -> None:
    """Create/refresh the role groups; each role includes the ones before it."""
    granted = []
    for role in ROLE_ORDER:
        granted += ROLE_PERMISSIONS[role]
        group, _ = Group.objects.get_or_create(name=role)
        perms = []
        for code in granted:
            app_label, codename = code.split(".")
            perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
            if perm:
                perms.append(perm)
        group.permissions.set(perms)


def role_of(user) -> str:
    if user.is_superuser:
        return "admin"
    names = set(user.groups.values_list("name", flat=True))
    for role in reversed(ROLE_ORDER):
        if role in names:
            return role
    return "none"


def visible_sites(user):
    if user.is_superuser or user.has_perm("operations.view_all_sites"):
        return Site.objects.all()
    return Site.objects.filter(members__user=user)


def can_see_site(user, site_id: int) -> bool:
    return visible_sites(user).filter(pk=site_id).exists()
