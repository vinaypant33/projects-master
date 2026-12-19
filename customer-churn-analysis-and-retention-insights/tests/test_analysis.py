import math

import numpy as np
import pandas as pd
import pytest

from churnlens.cohorts import retention_curves, retention_matrix
from churnlens.drivers import churn_by_attribute, wilson
from churnlens.features import snapshot
from churnlens.recommend import next_best_action, plan, segment_priorities
from churnlens.risk import check_no_overlap, evaluate, top_decile
from churnlens.segments import SEGMENT_ORDER, segment


def test_retention_matrix_starts_at_one_and_never_rises(conn):
    m = retention_matrix(conn)
    ages = [c for c in m.columns if c != "size"]
    assert np.allclose(m[0], 1.0)
    diffs = m[ages].diff(axis=1).iloc[:, 1:]
    assert (diffs.fillna(0) <= 1e-12).all().all()


def test_retention_matrix_masks_unreached_ages(conn):
    m = retention_matrix(conn)
    newest = m.index.max()
    assert math.isnan(m.loc[newest, 6])


def test_retention_curves_by_channel(conn):
    curves = retention_curves(conn, "channel")
    assert set(curves.columns) == {"organic", "paid_social", "referral", "partner", "search"}
    with pytest.raises(ValueError):
        retention_curves(conn, "region; DROP TABLE customers")


def test_snapshot_only_contains_customers_active_at_cutoff(conn):
    snap = snapshot(conn, "2023-12")
    act = pd.read_sql_query("SELECT customer_id FROM activity_monthly WHERE month = '2023-12'", conn)
    gone = pd.read_sql_query("SELECT customer_id FROM cancellations WHERE cancel_date < '2024-01-01'", conn)
    expected = set(act["customer_id"]) - set(gone["customer_id"])
    assert set(snap["customer_id"]) == expected


def test_snapshot_label_matches_cancellations(conn):
    snap = snapshot(conn, "2023-12", horizon=3)
    cancels = pd.read_sql_query(
        "SELECT customer_id FROM cancellations WHERE cancel_date BETWEEN '2024-01-01' AND '2024-03-31'", conn)
    churned = set(snap.loc[snap["churned"] == 1, "customer_id"])
    assert churned == set(cancels["customer_id"]) & set(snap["customer_id"])


def test_wilson_interval_contains_the_rate():
    lo, hi = wilson(20, 100)
    assert lo < 0.2 < hi and 0 <= lo and hi <= 1
    assert all(math.isnan(x) for x in wilson(0, 0))


def test_driver_bands_partition_the_snapshot(conn):
    snap = snapshot(conn, "2023-12")
    d = churn_by_attribute(snap)
    assert (d.groupby("attribute")["customers"].sum() == len(snap)).all()


def test_segments_are_known_labels(conn):
    seg = segment(snapshot(conn, "2023-12"))
    assert set(seg["segment"].astype(str)) <= set(SEGMENT_ORDER)
    assert seg["r_score"].between(1, 5).all() and seg["f_score"].between(1, 5).all()


def test_top_decile_metrics():
    y = np.array([1] * 10 + [0] * 90)
    p = np.linspace(1, 0, 100)
    out = top_decile(y, p)
    assert out["top10_capture"] == 1.0 and out["top10_lift"] == pytest.approx(10.0)
    assert evaluate(y, p)["roc_auc"] == pytest.approx(1.0)


def test_overlapping_label_windows_are_rejected():
    with pytest.raises(ValueError, match="see the future"):
        check_no_overlap(["2024-03", "2024-05"], "2024-06", horizon=3)
    check_no_overlap(["2024-03"], "2024-06", horizon=3)


def test_next_best_action_rules():
    base = {"tickets_3": 0, "sessions_avg_3": 6, "tenure_months": 8, "plan": "standard",
            "signup_discount": 0, "revenue_3": 60}
    assert next_best_action({**base, "tickets_3": 3}) == "service_recovery"
    assert next_best_action({**base, "sessions_avg_3": 0.5}) == "re_engagement"
    assert next_best_action({**base, "tenure_months": 1}) == "onboarding"
    assert next_best_action({**base, "plan": "basic", "signup_discount": 1}) == "plan_fit"
    assert next_best_action({**base, "revenue_3": 300}) == "vip_outreach"
    assert next_best_action(base) == "lifecycle_email"


def test_priorities_sum_revenue_at_risk(conn):
    snap = segment(snapshot(conn, "2023-12")).assign(risk=0.2)
    planned = plan(snap)
    pr = segment_priorities(planned)
    assert pr["revenue_at_risk"].sum() == pytest.approx(0.2 * snap["revenue_3"].sum() / 3)
    assert list(pr["revenue_at_risk"]) == sorted(pr["revenue_at_risk"], reverse=True)
