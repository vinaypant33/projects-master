from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from ..access import ROLE_ORDER, role_of
from ..http import ApiError, api_view, json_body
from ..models import Membership, Site


def serialize(u: User) -> dict:
    return {"id": u.id, "username": u.username, "name": u.get_full_name() or u.username, "email": u.email,
            "role": role_of(u), "is_active": u.is_active,
            "sites": sorted(u.memberships.values_list("site__code", flat=True)),
            "last_login": u.last_login.isoformat() if u.last_login else None}


def _apply(user, data, errors):
    if "role" in data:
        if data["role"] not in ROLE_ORDER:
            errors["role"] = [f"Must be one of {', '.join(ROLE_ORDER)}."]
    if "sites" in data:
        codes = data["sites"]
        if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
            errors["sites"] = ["Must be a list of site codes."]
        else:
            known = dict(Site.objects.filter(code__in=codes).values_list("code", "id"))
            missing = sorted(set(codes) - set(known))
            if missing:
                errors["sites"] = [f"Unknown site(s): {', '.join(missing)}."]
    if "is_active" in data and not isinstance(data["is_active"], bool):
        errors["is_active"] = ["Must be true or false."]
    if errors:
        raise ApiError(422, "Please correct the highlighted fields.", errors)
    with transaction.atomic():
        if "is_active" in data:
            user.is_active = data["is_active"]
        user.save()
        if "role" in data:
            user.groups.set([Group.objects.get(name=data["role"])])
        if "sites" in data:
            Membership.objects.filter(user=user).delete()
            Membership.objects.bulk_create(Membership(user=user, site=s)
                                           for s in Site.objects.filter(code__in=data["sites"]))


@api_view(methods=("GET", "POST"), perm={"GET": "auth.view_user", "POST": "auth.add_user"})
def collection(request):
    if request.method == "GET":
        return {"items": [serialize(u) for u in User.objects.order_by("username").prefetch_related("groups")]}
    data = json_body(request)
    errors = {}
    username = str(data.get("username", "")).strip()
    if not username:
        errors["username"] = ["This field is required."]
    elif User.objects.filter(username=username).exists():
        errors["username"] = ["Already taken."]
    candidate = User(username=username, email=str(data.get("email", "")), first_name=str(data.get("first_name", "")))
    try:
        validate_password(str(data.get("password", "")), candidate)
    except ValidationError as e:
        errors["password"] = e.messages
    if "role" not in data:
        errors["role"] = ["This field is required."]
    if errors:
        _apply(candidate, {k: v for k, v in data.items() if k in ("role", "sites")}, errors)
    candidate.set_password(data["password"])
    _apply(candidate, {k: v for k, v in data.items() if k in ("role", "sites", "is_active")}, {})
    return serialize(candidate), 201


@api_view(methods=("PATCH",), perm="auth.change_user")
def detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    data = json_body(request)
    unknown = set(data) - {"role", "sites", "is_active"}
    if unknown or not data:
        raise ApiError(422, "Send role, sites and/or is_active.", {k: ["Unknown field."] for k in unknown})
    if user == request.user and (data.get("is_active") is False or data.get("role", "admin") != "admin"):
        raise ApiError(409, "You cannot demote or deactivate yourself.")
    _apply(user, data, {})
    return serialize(user)
