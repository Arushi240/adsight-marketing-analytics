"""Tests: KPI maths, A/B statistics, and that the models recover the effects planted in the synthetic data."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adsight import abtest, budget, customers, forecast, kpis  # noqa: E402
from adsight.data import load_all  # noqa: E402

TRUE_ELASTICITY = {  # from scripts/generate_data.py
    "Search - Brand": 0.35, "Search - Generic": 0.70, "Shopping - All Products": 0.75,
    "Meta - Prospecting": 0.80, "Meta - Retargeting": 0.40, "Display - Programmatic": 0.50,
}


@pytest.fixture(scope="module")
def data():
    return load_all()


def test_ratios_use_summed_totals():
    df = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-02"]), "spend": [100, 300],
                       "impressions": [1000, 1000], "clicks": [10, 90], "conversions": [1, 9], "revenue": [50, 1150]})
    t = kpis.totals(df)
    assert t["CPA"] == pytest.approx(40)        # 400 / 10, not mean(100, 33.3)
    assert t["ROAS"] == pytest.approx(3.0)
    assert t["CTR"] == pytest.approx(5.0)


def test_safe_division_returns_nan():
    assert np.isnan(kpis.safe_div(1, 0))


def test_two_proportion_matches_known_values():
    r = abtest.two_proportion_test(10000, 300, 10000, 360)
    assert r.relative_lift == pytest.approx(20.0)
    assert r.p_value == pytest.approx(0.0175, abs=0.001)
    assert r.significant


def test_sample_size_reasonable():
    # 3% baseline, 10% relative lift: textbook answer is about 53,000 per group.
    assert 50_000 < abtest.sample_size(0.03, 0.10) < 56_000


def test_data_is_consistent(data):
    m, o = data["marketing"], data["orders"]
    assert m["conversions"].sum() == len(o)
    assert m["revenue"].sum() == pytest.approx(o["order_value"].sum(), rel=1e-6)
    assert (m["clicks"] >= m["conversions"]).all()


def test_elasticities_recovered(data):
    curves = {c.campaign: c for c in budget.fit_response_curves(data["marketing"])}
    for campaign, true in TRUE_ELASTICITY.items():
        assert abs(curves[campaign].elasticity - true) < 0.15, campaign


def test_optimiser_keeps_budget_and_improves_revenue(data):
    plan = budget.optimise_budget(budget.fit_response_curves(data["marketing"]), 0, 30)
    assert plan["recommended_spend"].sum() == pytest.approx(plan["current_spend"].sum(), rel=1e-6)
    assert plan["expected_revenue"].sum() >= plan["current_revenue"].sum()
    # Display is planted as over-funded, so it should be cut.
    assert plan.set_index("campaign").loc["Display - Programmatic", "change_pct"] < 0


def test_forecast_backtest_is_accurate(data):
    fc = forecast.forecast_revenue(data["marketing"])
    assert fc.mape < 15
    assert len(fc.forecast) == 13


def test_black_friday_dates():
    assert forecast.black_friday(2024) == pd.Timestamp("2024-11-29")
    assert forecast.black_friday(2025) == pd.Timestamp("2025-11-28")


def test_rfm_covers_every_customer(data):
    r = customers.rfm(data["orders"])
    assert len(r) == data["orders"]["customer_id"].nunique()
    assert set(r["segment"]) <= set(customers.SEGMENT_ORDER)
