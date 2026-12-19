"""Idempotency keys for POST requests that move stock.

A client that times out cannot tell whether its "receive 50 units" request
was applied. Sending the same ``Idempotency-Key`` header again returns the
stored response (marked ``Idempotent-Replay: true``) instead of receiving the
goods twice. Re-using a key with a different body is rejected (422).

Successful responses are stored for each (user, key). Keys are kept 24 h.
"""
import hashlib
import json
from functools import wraps

from flask import request

from .auth import current_user
from .db import get_db
from .errors import APIError

TTL = "-24 hours"


class KeyReused(APIError):
    status, type = 422, "idempotency_key_reused"


def idempotent(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        key = request.headers.get("Idempotency-Key")
        if not key:
            return view(*args, **kwargs)
        if len(key) > 100:
            raise KeyReused("Idempotency-Key must be at most 100 characters")
        user = current_user()
        conn = get_db()
        conn.execute("DELETE FROM idempotency_keys WHERE created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', ?)", (TTL,))
        digest = hashlib.sha256(request.method.encode() + request.path.encode() + request.get_data()).hexdigest()
        stored = conn.execute("SELECT * FROM idempotency_keys WHERE user_id = ? AND key = ?", (user["id"], key)).fetchone()
        if stored:
            if stored["request_hash"] != digest:
                raise KeyReused("this Idempotency-Key was used for a different request")
            return json.loads(stored["response"]), stored["status"], {"Idempotent-Replay": "true"}
        result = view(*args, **kwargs)
        body, status = (result if isinstance(result, tuple) else (result, 200))[:2]
        if 200 <= status < 300:
            conn.execute("INSERT OR IGNORE INTO idempotency_keys (user_id, key, method, path, request_hash, status, response)"
                         " VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (user["id"], key, request.method, request.path, digest, status, json.dumps(body)))
        return result
    return wrapper
