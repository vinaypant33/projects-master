"""Small helpers for a JSON API on plain Django views (no DRF installed).

``api_view`` wraps a view: allowed methods, login, Django permission checks,
JSON body parsing, and turning errors into JSON:

    {"error": "...", "fields": {"due_at": ["..."]}}

Input is validated with ordinary Django forms (see ``forms.py``), so field
errors come from the same machinery Django admin uses.
"""
import json
from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse


class ApiError(Exception):
    def __init__(self, status: int, message: str, fields: dict = None):
        super().__init__(message)
        self.status, self.message, self.fields = status, message, fields or {}


def json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        raise ApiError(400, "Request body is not valid JSON.")
    if not isinstance(data, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    return data


def form_or_error(form):
    if not form.is_valid():
        raise ApiError(422, "Please correct the highlighted fields.",
                       {k: [str(m) for m in v] for k, v in form.errors.items()})
    return form.cleaned_data


def api_view(methods=("GET",), login=True, perm=None):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            try:
                if request.method not in methods:
                    raise ApiError(405, f"Method {request.method} not allowed.")
                if login and not request.user.is_authenticated:
                    raise ApiError(401, "Please sign in.")
                needed = perm.get(request.method) if isinstance(perm, dict) else perm
                if needed and not request.user.has_perm(needed):
                    raise ApiError(403, "You do not have permission to do this.")
                result = view(request, *args, **kwargs)
            except ApiError as e:
                body = {"error": e.message}
                if e.fields:
                    body["fields"] = e.fields
                return JsonResponse(body, status=e.status)
            except Http404 as e:
                return JsonResponse({"error": str(e) or "Not found."}, status=404)
            except PermissionDenied:
                return JsonResponse({"error": "You do not have permission to do this."}, status=403)
            except ValidationError as e:
                fields = e.message_dict if hasattr(e, "error_dict") else {"__all__": e.messages}
                return JsonResponse({"error": "Please correct the highlighted fields.", "fields": fields}, status=422)
            if isinstance(result, tuple):
                data, status = result
                return JsonResponse(data, status=status, safe=False)
            return result if hasattr(result, "status_code") else JsonResponse(result, safe=False)
        return wrapper
    return decorator
