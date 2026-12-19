from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie

from ..access import role_of, visible_sites
from ..http import ApiError, api_view, json_body


def me_payload(request) -> dict:
    user = request.user
    perms = sorted(p for p in user.get_all_permissions() if p.startswith(("operations.", "auth.")))
    return {
        "user": {"id": user.id, "username": user.username, "name": user.get_full_name() or user.username,
                 "email": user.email, "role": role_of(user)},
        "permissions": perms,
        "sites": [{"id": s.id, "code": s.code, "name": s.name} for s in visible_sites(user)],
        "csrf_token": get_token(request),
    }


@ensure_csrf_cookie
@api_view(login=False)
def csrf(request):
    """First call of the SPA: sets the csrftoken cookie and returns the token."""
    return {"csrf_token": get_token(request)}


@api_view(methods=("POST",), login=False)
def login_view(request):
    data = json_body(request)
    user = authenticate(request, username=str(data.get("username", "")), password=str(data.get("password", "")))
    if user is None:
        raise ApiError(401, "Username or password is incorrect.")
    login(request, user)  # rotates the session id and the CSRF token
    return me_payload(request)


@api_view(methods=("POST",))
def logout_view(request):
    logout(request)
    return {"ok": True}


@api_view()
def me(request):
    return me_payload(request)
