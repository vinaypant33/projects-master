"""Flask API around a saved classifier.

    GET  /health               model kind and validation score
    POST /classify             {"text": "..."} or {"texts": ["...", ...]}

Each result carries both labels with probabilities and a suggested queue
priority: P1 for high urgency, P2 for medium (or low urgency from an unhappy
customer), P3 otherwise.
"""
from __future__ import annotations

from flask import Flask, jsonify, request

MAX_TEXTS = 100
MAX_CHARS = 5000


def priority(sentiment: str, urgency: str) -> str:
    if urgency == "high":
        return "P1"
    if urgency == "medium" or sentiment == "negative":
        return "P2"
    return "P3"


def create_app(clf) -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "model": clf.name,
                        "best_val_macro_f1": getattr(clf, "best_val_f1_", None)})

    @app.post("/classify")
    def classify():
        body = request.get_json(silent=True) or {}
        texts = body.get("texts") if "texts" in body else [body.get("text")]
        if not texts or not all(isinstance(t, str) and t.strip() for t in texts):
            return jsonify({"error": "send a non-empty 'text' or a list of 'texts'"}), 400
        if len(texts) > MAX_TEXTS or any(len(t) > MAX_CHARS for t in texts):
            return jsonify({"error": f"at most {MAX_TEXTS} texts of {MAX_CHARS} characters"}), 413
        probs = clf.predict_proba(texts)
        results = []
        for i, text in enumerate(texts):
            item = {"text": text}
            for task in ("sentiment", "urgency"):
                p = probs[task][i]
                label = max(p, key=p.get)
                item[task] = {"label": label, "probability": round(p[label], 4),
                              "probabilities": {k: round(v, 4) for k, v in p.items()}}
            item["priority"] = priority(item["sentiment"]["label"], item["urgency"]["label"])
            results.append(item)
        return jsonify({"results": results})

    return app
