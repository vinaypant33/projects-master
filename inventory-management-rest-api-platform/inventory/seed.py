"""Demo data, generated with a fixed seed through the same services the API
uses (so the ledger, levels and outbox are consistent).

Demo users - local development only:

    admin@example.com    / admin-demo-pass
    manager@example.com  / manager-demo-pass
    clerk@example.com    / clerk-demo-pass
    viewer@example.com   / viewer-demo-pass
"""
import random

from .auth import hash_password
from .db import transaction
from .services import catalog, orders, stock

USERS = [(role, f"{role}@example.com", f"{role}-demo-pass") for role in ("admin", "manager", "clerk", "viewer")]
WAREHOUSES = [("PUN", "Pune DC", "Pune"), ("BLR", "Bengaluru DC", "Bengaluru"), ("DEL", "Delhi Hub", "Delhi")]
CATEGORIES = {"fasteners": (0.05, 2), "tools": (5, 80), "electrical": (1, 40), "safety": (2, 30), "packaging": (0.2, 5)}


def seed(conn, n_products: int = 120, n_orders: int = 300, seed: int = 7) -> dict:
    rng = random.Random(seed)
    with transaction(conn):
        for role, email, password in USERS:
            conn.execute("INSERT OR IGNORE INTO users (email, name, role, password_hash) VALUES (?, ?, ?, ?)",
                         (email, role.title() + " User", role, hash_password(password)))
        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
            return {"skipped": "database already has products"}
        for code, name, city in WAREHOUSES:
            catalog.create_warehouse(conn, {"code": code, "name": name, "city": city})
        for i in range(1, n_products + 1):
            cat = rng.choice(list(CATEGORIES))
            lo, hi = CATEGORIES[cat]
            cost = round(rng.uniform(lo, hi), 2)
            catalog.create_product(conn, {"sku": f"{cat[:3].upper()}-{i:04d}", "name": f"{cat.title()} item {i}",
                                          "category": cat, "unit_cost": cost,
                                          "unit_price": round(cost * rng.uniform(1.2, 1.8), 2),
                                          "reorder_level": rng.choice([0, 10, 20, 50])})
        for pid in range(1, n_products + 1):
            for wid in rng.sample([1, 2, 3], rng.randint(1, 3)):
                stock.receive(conn, pid, wid, rng.randint(5, 400), reference=f"PO-{rng.randint(1000, 9999)}")
    fulfilled = cancelled = short = 0
    stocked = [tuple(r) for r in conn.execute("SELECT product_id, warehouse_id FROM stock_levels ORDER BY 1, 2")]
    for n in range(1, n_orders + 1):
        lines = [{"product_id": pid, "warehouse_id": wid, "quantity": rng.randint(1, 40)}
                 for pid, wid in rng.sample(stocked, rng.randint(1, 4))]
        try:
            with transaction(conn):
                orders.reserve_order(conn, f"SO-{n:05d}", lines)
        except Exception:
            short += 1
            continue
        with transaction(conn):
            if rng.random() < 0.8:
                orders.fulfil_order(conn, f"SO-{n:05d}")
                fulfilled += 1
            elif rng.random() < 0.5:
                orders.cancel_order(conn, f"SO-{n:05d}")
                cancelled += 1
    return {"products": n_products, "orders_fulfilled": fulfilled, "orders_cancelled": cancelled,
            "orders_rejected_short": short, "orders_open": n_orders - fulfilled - cancelled - short}
