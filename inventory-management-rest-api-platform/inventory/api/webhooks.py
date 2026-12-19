import secrets

from flask import Blueprint, request

from ..auth import require
from ..db import get_db, row, rows, transaction
from ..errors import NotFound, ValidationFailed
from ..services import events
from ..validation import Field, query_int, validate

bp = Blueprint("webhooks", __name__)

WEBHOOK = {"url": Field(str, required=True, max_length=500, pattern=r"https?://\S+"),
           "events": Field(str, required=True, max_length=300)}


def _hook(webhook_id: int) -> dict:
    hook = row(get_db().execute("SELECT id, url, events, active, created_at FROM webhooks WHERE id = ?",
                                (webhook_id,)).fetchone())
    if hook is None:
        raise NotFound(f"webhook {webhook_id} not found")
    return hook


@bp.get("/webhooks")
@require("webhooks:manage")
def list_hooks():
    return {"items": rows(get_db().execute("SELECT id, url, events, active, created_at FROM webhooks ORDER BY id")),
            "events": list(events.EVENTS)}


@bp.post("/webhooks")
@require("webhooks:manage")
def create_hook():
    d = validate(request.get_json(silent=True), WEBHOOK)
    wanted = [e.strip() for e in d["events"].split(",") if e.strip()]
    unknown = [e for e in wanted if e != "*" and e not in events.EVENTS]
    if not wanted or unknown:
        raise ValidationFailed("request body is invalid",
                               errors={"events": f"unknown event(s): {', '.join(unknown) or 'none given'}"})
    secret = secrets.token_hex(24)
    with transaction() as conn:
        hook_id = conn.execute("INSERT INTO webhooks (url, secret, events) VALUES (?, ?, ?)",
                               (d["url"], secret, ",".join(wanted))).lastrowid
    # the secret is shown once, at creation, like most webhook providers
    return {**_hook(hook_id), "secret": secret}, 201


@bp.delete("/webhooks/<int:webhook_id>")
@require("webhooks:manage")
def delete_hook(webhook_id: int):
    _hook(webhook_id)
    with transaction() as conn:
        conn.execute("UPDATE webhooks SET active = 0 WHERE id = ?", (webhook_id,))
    return "", 204


@bp.get("/webhooks/<int:webhook_id>/deliveries")
@require("webhooks:manage")
def deliveries(webhook_id: int):
    _hook(webhook_id)
    limit = query_int(request.args, "limit", 50, 1, 500)
    return {"items": rows(get_db().execute(
        """SELECT d.id, o.event, d.status, d.attempts, d.last_status, d.last_error, d.delivered_at
           FROM deliveries d JOIN outbox o ON o.id = d.outbox_id WHERE d.webhook_id = ?
           ORDER BY d.id DESC LIMIT ?""", (webhook_id, limit)))}


@bp.post("/webhooks/dispatch")
@require("webhooks:manage")
def dispatch():
    """Deliver what is due now (normally done by `python -m inventory dispatch`)."""
    with transaction() as conn:
        return events.deliver_due(conn)
