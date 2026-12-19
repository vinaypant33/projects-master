"""Generate a synthetic legacy database that has the same problems as the real one.

The data is random but reproducible (fixed seed), so tests and the reconciliation
numbers in the README stay stable.
"""
import datetime as dt
import random
import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "legacy" / "schema.sql"

CITIES = ["Delhi", "Mumbai", "Bengaluru", "Pune", "Hyderabad", "Chennai", "Dublin"]
SEGMENTS = ["Retail", "SMB", "Enterprise"]
CATEGORIES = {
    "Electronics": (800, 45000),
    "Home": (150, 9000),
    "Office": (40, 2500),
    "Sports": (200, 12000),
}
STATUSES = ["COMPLETE"] * 12 + ["complete", "Complete ", "Cancelled", "CANCELLED", "RETURNED"]


def _price_text(rng, value):
    style = rng.random()
    if style < 0.6:
        return f"{value:.2f}"
    if style < 0.85:
        return f"{value:,.2f}"
    return f"${value:.2f}"


def _date_text(rng, day):
    return day.strftime("%d/%m/%Y") if rng.random() < 0.3 else day.isoformat()


def seed(conn: sqlite3.Connection, n_customers=120, n_products=60, n_orders=1500, seed=42):
    rng = random.Random(seed)
    conn.executescript(SCHEMA.read_text())
    conn.executescript("DELETE FROM legacy_orders; DELETE FROM legacy_customers; DELETE FROM legacy_products;")

    customers = []
    for i in range(1, n_customers + 1):
        code = f"C{i:05d}"
        name = f"Customer {i}"
        city, segment = rng.choice(CITIES), rng.choice(SEGMENTS)
        created = dt.date(2019, 1, 1) + dt.timedelta(days=rng.randint(0, 1500))
        customers.append((code, name, city, segment))
        conn.execute("INSERT INTO legacy_customers VALUES (?,?,?,?,?,?)",
                     (code, name, f"c{i}@example.com", city, segment, created.isoformat()))
        if rng.random() < 0.08:  # duplicate row with a later, moved address
            later = created + dt.timedelta(days=rng.randint(30, 400))
            conn.execute("INSERT INTO legacy_customers VALUES (?,?,?,?,?,?)",
                         (code, name, f"c{i}@example.com", rng.choice(CITIES), segment, later.isoformat()))

    products = []
    for i in range(1, n_products + 1):
        sku = f"SKU-{i:04d}"
        category = rng.choice(list(CATEGORIES))
        low, high = CATEGORIES[category]
        price = round(rng.uniform(low, high), 2)
        products.append((sku, f"{category} item {i}", category, price))
        conn.execute("INSERT INTO legacy_products VALUES (?,?,?,?,?)",
                     (sku, f"{category} item {i}", category, _price_text(rng, price),
                      rng.choice(["Y", "Y", "Y", "N", None])))

    start = dt.date(2022, 1, 1)
    for o in range(1, n_orders + 1):
        code, name, city, segment = rng.choice(customers)
        day = start + dt.timedelta(days=rng.randint(0, 1000))
        status = rng.choice(STATUSES)
        for line in range(1, rng.randint(1, 4) + 1):
            sku, pname, category, price = rng.choice(products)
            discount = rng.choice([None, None, 5, 10, 15])
            conn.execute(
                "INSERT INTO legacy_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f"SO-{o:06d}", line, _date_text(rng, day), code, name, city, segment,
                 sku, pname, category, _price_text(rng, price), rng.randint(1, 6), discount, status))
    conn.commit()
