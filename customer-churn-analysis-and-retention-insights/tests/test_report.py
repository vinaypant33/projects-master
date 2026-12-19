import pytest

from churnlens.analysis import plan_cutoffs, run
from churnlens.report import render


def test_plan_cutoffs_keep_labels_inside_the_data():
    cut = plan_cutoffs("2024-12", horizon=3)
    assert cut["valid"] == "2024-08" and cut["train"][-1] == "2024-05" and cut["score"] == "2024-12"


@pytest.fixture(scope="module")
def results(conn):
    return run(conn, top_targets=50)


def test_report_is_self_contained(results):
    html = render(results)
    assert html.startswith("<!DOCTYPE html>")
    assert "<svg" in html and "<script" not in html
    assert "http://" not in html and "https://" not in html
    for heading in ("The churn picture", "Why they say they leave", "Cohorts", "What drives churn", "Segments",
                    "Churn risk score", "Retention plan"):
        assert heading in html


def test_targets_are_ranked(results):
    t = results["targets"]
    assert len(t) == 50
    assert list(t["revenue_at_risk"]) == sorted(t["revenue_at_risk"], reverse=True)
