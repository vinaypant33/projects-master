"""Products and warehouses."""
from ..db import row, rows
from ..errors import NotFound, PreconditionFailed

PRODUCT_SORTS = {"sku", "name", "category", "unit_cost", "unit_price", "created_at", "updated_at"}


def list_products(conn, page: int, per_page: int, q: str = None, category: str = None, active=None,
                  sort: str = "sku") -> tuple:
    where, params = [], []
    if q:
        where.append("(p.sku LIKE ? OR p.name LIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    if category:
        where.append("p.category = ?")
        params.append(category)
    if active is not None:
        where.append("p.active = ?")
        params.append(int(active))
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    desc = sort.startswith("-")
    column = sort.lstrip("-")
    if column not in PRODUCT_SORTS:
        column, desc = "sku", False
    total = conn.execute(f"SELECT COUNT(*) FROM products p {clause}", params).fetchone()[0]
    items = rows(conn.execute(
        f"""SELECT p.*, COALESCE(SUM(s.on_hand), 0) AS on_hand, COALESCE(SUM(s.reserved), 0) AS reserved
            FROM products p LEFT JOIN stock_levels s ON s.product_id = p.id
            {clause} GROUP BY p.id ORDER BY p.{column} {'DESC' if desc else 'ASC'}, p.id
            LIMIT ? OFFSET ?""", params + [per_page, (page - 1) * per_page]))
    for item in items:
        item["available"] = item["on_hand"] - item["reserved"]
    return items, total


def get_product(conn, product_id: int) -> dict:
    p = row(conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone())
    if p is None:
        raise NotFound(f"product {product_id} not found")
    p["stock"] = rows(conn.execute(
        """SELECT w.id AS warehouse_id, w.code AS warehouse, s.on_hand, s.reserved, s.on_hand - s.reserved AS available
           FROM stock_levels s JOIN warehouses w ON w.id = s.warehouse_id
           WHERE s.product_id = ? ORDER BY w.code""", (product_id,)))
    return p


def create_product(conn, data: dict) -> int:
    cols = ", ".join(data)
    marks = ", ".join("?" for _ in data)
    return conn.execute(f"INSERT INTO products ({cols}) VALUES ({marks})", tuple(data.values())).lastrowid


def update_product(conn, product_id: int, data: dict, expected_version: int = None) -> None:
    """``expected_version`` (from If-Match) makes the update conditional, so
    two people editing the same product cannot silently overwrite each other."""
    current = conn.execute("SELECT version FROM products WHERE id = ?", (product_id,)).fetchone()
    if current is None:
        raise NotFound(f"product {product_id} not found")
    if expected_version is not None and current["version"] != expected_version:
        raise PreconditionFailed(f"product {product_id} was changed (now version {current['version']}); "
                                 "GET it again and retry", current_version=current["version"])
    if not data:
        return
    sets = ", ".join(f"{k} = ?" for k in data)
    conn.execute(f"""UPDATE products SET {sets}, version = version + 1,
                     updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?""",
                 (*data.values(), product_id))


def list_warehouses(conn) -> list:
    return rows(conn.execute(
        """SELECT w.*, COALESCE(SUM(s.on_hand), 0) AS units_on_hand,
                  COALESCE(SUM(s.on_hand * p.unit_cost), 0) AS stock_value
           FROM warehouses w LEFT JOIN stock_levels s ON s.warehouse_id = w.id
           LEFT JOIN products p ON p.id = s.product_id
           GROUP BY w.id ORDER BY w.code"""))


def get_warehouse(conn, warehouse_id: int) -> dict:
    w = row(conn.execute("SELECT * FROM warehouses WHERE id = ?", (warehouse_id,)).fetchone())
    if w is None:
        raise NotFound(f"warehouse {warehouse_id} not found")
    return w


def create_warehouse(conn, data: dict) -> int:
    return conn.execute("INSERT INTO warehouses (code, name, city) VALUES (?, ?, ?)",
                        (data["code"], data["name"], data.get("city"))).lastrowid
