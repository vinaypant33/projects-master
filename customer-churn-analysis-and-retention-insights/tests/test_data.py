import pandas as pd

from churnlens.db import query_names, run_query, table
from churnlens.simulate import simulate


def test_simulation_is_reproducible():
    a, b = simulate(n_customers=200, months=8, seed=1), simulate(n_customers=200, months=8, seed=1)
    pd.testing.assert_frame_equal(a.activity, b.activity)
    pd.testing.assert_frame_equal(a.cancellations, b.cancellations)


def test_no_activity_after_cancellation(conn):
    act = table(conn, "activity_monthly")
    cancels = table(conn, "cancellations")
    cancels["cancel_month"] = cancels["cancel_date"].str[:7]
    merged = act.merge(cancels, on="customer_id")
    assert (merged["month"] <= merged["cancel_month"]).all()


def test_no_activity_before_signup(conn):
    act = table(conn, "activity_monthly").merge(table(conn, "customers"), on="customer_id")
    assert (act["month"] >= act["signup_date"].str[:7]).all()


def test_monthly_kpis_reconcile_with_tables(conn):
    kpis = run_query(conn, "monthly_kpis")
    assert kpis["cancellations"].sum() == len(table(conn, "cancellations"))
    assert kpis["active"].sum() == len(table(conn, "activity_monthly"))
    assert kpis["churn_rate"].between(0, 1).all()


def test_segment_hazard_covers_every_customer(conn):
    seg = run_query(conn, "churn_by_segment")
    n = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    assert (seg.groupby("dimension")["customers"].sum() == n).all()


def test_all_queries_run(conn):
    for name in query_names():
        assert not run_query(conn, name).empty
