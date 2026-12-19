"""Request ids and the audit log.

Every response carries ``X-Request-ID`` (the client's, if it sent a sane one,
otherwise a new one), so a support ticket can be matched to log lines. Every
request that is not a read (POST, PATCH, PUT, DELETE) is written to
``audit_log`` with the user, the outcome and the duration - including
rejected ones (403, 409, 422), which is usually what an investigation needs.
"""
import re
import time
import uuid

from flask import Blueprint, g, request

from .auth import require
from .db import connect, get_db, rows
from .validation import query_int

WRITE_METHODS = {"POST", "PATCH", "PUT", "DELETE"}
bp = Blueprint("audit", __name__)


def register(app) -> None:
    @app.before_request
    def start():
        incoming = request.headers.get("X-Request-ID", "")
        g.request_id = incoming if re.fullmatch(r"[A-Za-z0-9._-]{8,64}", incoming) else uuid.uuid4().hex
        g.started = time.perf_counter()

    @app.after_request
    def finish(response):
        response.headers["X-Request-ID"] = g.get("request_id", "")
        if request.method in WRITE_METHODS and request.path.startswith("/api/") and \
                not request.path.endswith("/auth/token"):
            user = g.get("user")
            # separate connection: the request's own transaction may have been rolled back
            conn = connect(app.config["DATABASE"]) if app.config["DATABASE"] != ":memory:" else get_db()
            try:
                conn.execute("""INSERT INTO audit_log (request_id, user_id, method, path, status, duration_ms, remote_addr)
                                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                             (g.request_id, user["id"] if user else None, request.method, request.path,
                              response.status_code, round((time.perf_counter() - g.started) * 1000, 2),
                              request.remote_addr))
            finally:
                if conn is not get_db():
                    conn.close()
        return response


@bp.get("/audit")
@require("audit:read")
def audit_log():
    where, params = [], []
    if request.args.get("user_id"):
        where.append("a.user_id = ?")
        params.append(query_int(request.args, "user_id", 0, 1, 10**9))
    if request.args.get("status"):
        where.append("a.status = ?")
        params.append(query_int(request.args, "status", 0, 100, 599))
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    limit = query_int(request.args, "limit", 100, 1, 1000)
    return {"items": rows(get_db().execute(
        f"""SELECT a.*, u.email FROM audit_log a LEFT JOIN users u ON u.id = a.user_id {clause}
            ORDER BY a.id DESC LIMIT ?""", params + [limit]))}
