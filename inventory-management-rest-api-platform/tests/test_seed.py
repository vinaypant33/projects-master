from inventory.db import get_db
from inventory.seed import seed
from inventory.services.stock import reconcile


def test_seed_is_consistent_and_idempotent(app):
    with app.app_context():
        result = seed(get_db(), n_products=30, n_orders=60)
        assert result["products"] == 30 and result["orders_fulfilled"] > 0
        assert reconcile(get_db()) == []
        assert "skipped" in seed(get_db())
        reserved = get_db().execute("SELECT COALESCE(SUM(reserved), 0) FROM stock_levels").fetchone()[0]
        active = get_db().execute("SELECT COALESCE(SUM(quantity), 0) FROM reservations WHERE status = 'active'").fetchone()[0]
        assert reserved == active
