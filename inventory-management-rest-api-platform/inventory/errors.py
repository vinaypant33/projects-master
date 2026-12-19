"""API errors, rendered as RFC 7807 problem documents.

Services raise these; the handlers turn them (and Werkzeug's HTTP errors)
into ``application/problem+json`` with a stable ``type`` a client can switch on.
"""
import sqlite3

from flask import jsonify
from werkzeug.exceptions import HTTPException


class APIError(Exception):
    status = 400
    type = "bad_request"

    def __init__(self, detail: str, **extra):
        super().__init__(detail)
        self.detail = detail
        self.extra = extra


class ValidationFailed(APIError):
    status, type = 422, "validation_failed"


class NotFound(APIError):
    status, type = 404, "not_found"


class Conflict(APIError):
    status, type = 409, "conflict"


class InsufficientStock(APIError):
    status, type = 409, "insufficient_stock"


class PreconditionFailed(APIError):
    status, type = 412, "precondition_failed"


class PreconditionRequired(APIError):
    status, type = 428, "precondition_required"


class Unauthorized(APIError):
    status, type = 401, "unauthorized"


class Forbidden(APIError):
    status, type = 403, "forbidden"


def problem(status: int, type_: str, detail: str, **extra):
    body = {"type": type_, "title": type_.replace("_", " "), "status": status, "detail": detail, **extra}
    resp = jsonify(body)
    resp.status_code = status
    resp.mimetype = "application/problem+json"
    return resp


def register(app) -> None:
    @app.errorhandler(APIError)
    def api_error(e: APIError):
        return problem(e.status, e.type, e.detail, **e.extra)

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        return problem(e.code, e.name.lower().replace(" ", "_"), e.description)

    @app.errorhandler(sqlite3.IntegrityError)
    def integrity_error(e):
        return problem(409, "conflict", f"constraint violated: {e}")
