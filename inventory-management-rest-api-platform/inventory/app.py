"""Application factory."""
import os

from flask import Flask

from . import audit, db, errors


def create_app(config: dict = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        DATABASE=os.environ.get("INVENTORY_DB", os.path.join(app.instance_path, "inventory.db")),
        SECRET_KEY=os.environ.get("INVENTORY_SECRET", "dev-only-change-me"),
        TOKEN_MAX_AGE=8 * 3600,
        JSON_SORT_KEYS=False,
    )
    if config:
        app.config.update(config)
    if app.config["DATABASE"] != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)

    app.teardown_appcontext(db.close_db)
    errors.register(app)
    audit.register(app)
    with app.app_context():
        db.init_schema(db.get_db())

    from .api import auth as auth_api, catalog as catalog_api, orders as orders_api, stock as stock_api
    from .api import reports as reports_api, webhooks as webhooks_api

    for bp in (auth_api.bp, catalog_api.bp, stock_api.bp, orders_api.bp, webhooks_api.bp, reports_api.bp, audit.bp):
        app.register_blueprint(bp, url_prefix="/api/v1")

    from . import openapi

    app.register_blueprint(openapi.bp)

    @app.get("/health")
    def health():
        db.get_db().execute("SELECT 1")
        return {"status": "ok"}

    return app
