import sqlite3

import pytest

from dwm.audit import audit
from dwm.checks import run_checks
from dwm.runner import build, build_order, compile_sql, dependencies, load_models
from dwm.seed import seed


@pytest.fixture()
def conn():
    c = sqlite3.connect(":memory:")
    seed(c, n_customers=30, n_products=15, n_orders=200, seed=7)
    yield c
    c.close()


def test_compile_replaces_refs():
    assert compile_sql("select * from {{ ref('stg_orders') }};") == "select * from stg_orders"


def test_build_order_respects_dependencies():
    order = build_order(load_models())
    for model, deps in dependencies(load_models()).items():
        for dep in deps:
            assert order.index(dep) < order.index(model)


def test_unknown_ref_is_rejected():
    with pytest.raises(ValueError):
        dependencies({"a": "select * from {{ ref('missing') }}"})


def test_audit_finds_known_problems(conn):
    report = audit(conn)
    assert set(report["legacy_orders"]["date_formats"]) <= {"YYYY-MM-DD", "DD/MM/YYYY"}
    assert report["legacy_products"]["duplicate_keys"] == 0


def test_staging_normalizes_dates_and_prices(conn):
    build(conn)
    bad_dates = conn.execute(
        "SELECT COUNT(*) FROM stg_orders WHERE order_date NOT LIKE '____-__-__'").fetchone()[0]
    null_prices = conn.execute("SELECT COUNT(*) FROM stg_orders WHERE unit_price IS NULL").fetchone()[0]
    assert bad_dates == 0 and null_prices == 0


def test_customers_are_deduplicated(conn):
    build(conn)
    raw = conn.execute("SELECT COUNT(DISTINCT customer_code) FROM legacy_customers").fetchone()[0]
    staged = conn.execute("SELECT COUNT(*) FROM stg_customers").fetchone()[0]
    assert raw == staged


def test_fact_keeps_every_order_line(conn):
    build(conn)
    legacy = conn.execute("SELECT COUNT(*) FROM legacy_orders").fetchone()[0]
    fact = conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    assert legacy == fact


def test_all_data_tests_pass(conn):
    build(conn)
    failures = [(name, n) for name, n in run_checks(conn) if n]
    assert failures == []


def test_orphan_customer_maps_to_unknown_member(conn):
    conn.execute("UPDATE legacy_orders SET customer_code = 'C99999' WHERE rowid = 1")
    build(conn)
    sk = conn.execute(
        "SELECT customer_sk FROM fact_sales WHERE order_ref = (SELECT order_ref FROM legacy_orders WHERE rowid = 1)"
        " AND order_line = (SELECT order_line FROM legacy_orders WHERE rowid = 1)").fetchone()[0]
    assert sk == -1
