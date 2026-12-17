"""Generate a realistic synthetic dataset for a fictional business.

The business: "Hearth & Oak", a fictional Irish online homeware retailer that
advertises on six channels. The data is synthetic on purpose: real ad-account
data is confidential, and a generated dataset lets us plant known effects
(diminishing returns, rising search costs, an over-funded channel) and then
check that the analysis finds them.

Outputs (in ./data):
    marketing_daily.csv  one row per campaign per day: spend, impressions, clicks, conversions, revenue
    orders.csv           one row per order, linked to a customer and the campaign that drove it
    customers.csv        one row per customer with first order date and acquisition channel
    ab_tests.csv         daily results of two website experiments

Run:  python scripts/generate_data.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = pd.Timestamp("2024-01-01")
END = pd.Timestamp("2025-12-31")
DATA_DIR = Path(__file__).resolve().parents[1] / "data"

# channel, campaign, base daily spend (EUR), ROAS at base spend, response elasticity (beta),
# CPM (EUR per 1,000 impressions), CTR, average order value (EUR),
# share of orders from returning customers, launch date
CAMPAIGNS = [
    ("Paid Search", "Search - Brand", 120, 9.0, 0.35, 18.0, 0.090, 88, 0.45, None),
    ("Paid Search", "Search - Generic", 380, 3.2, 0.70, 22.0, 0.035, 82, 0.20, None),
    ("Shopping", "Shopping - All Products", 300, 4.0, 0.75, 9.0, 0.012, 76, 0.20, None),
    ("Paid Social", "Meta - Prospecting", 250, 2.6, 0.80, 7.5, 0.009, 70, 0.15, None),
    ("Paid Social", "Meta - Retargeting", 90, 5.5, 0.40, 11.0, 0.014, 74, 0.60, None),
    ("TikTok", "TikTok - Creator Ads", 120, 1.8, 0.85, 5.0, 0.008, 58, 0.10, "2024-09-01"),
    ("Display", "Display - Programmatic", 320, 1.3, 0.50, 2.5, 0.0015, 79, 0.25, None),
    ("Email", "Email - Newsletter & Flows", 40, 14.0, 0.30, 0.6, 0.022, 81, 0.85, None),
]

MONTH_DEMAND = {1: 1.05, 2: 0.85, 3: 0.90, 4: 0.95, 5: 1.00, 6: 0.95,
                7: 0.90, 8: 0.92, 9: 1.00, 10: 1.08, 11: 1.35, 12: 1.45}
WEEKDAY_DEMAND = [1.05, 1.02, 1.00, 0.98, 0.92, 0.95, 1.08]  # Mon..Sun


def demand_index(dates: pd.DatetimeIndex) -> np.ndarray:
    """Customer demand on each day, before any advertising effect."""
    d = np.array([MONTH_DEMAND[m] for m in dates.month])
    d *= np.array([WEEKDAY_DEMAND[w] for w in dates.weekday])
    # Year-on-year growth of about 12%, applied smoothly through 2025.
    d *= 1 + 0.12 * np.clip((dates - pd.Timestamp("2025-01-01")).days / 365, 0, 1)
    for bf in ("2024-11-29", "2025-11-28"):  # Black Friday week
        mask = (dates >= pd.Timestamp(bf) - pd.Timedelta(days=4)) & (dates <= pd.Timestamp(bf) + pd.Timedelta(days=3))
        d[mask] *= 1.6
    for year in (2024, 2025):
        d[(dates >= f"{year}-12-24") & (dates <= f"{year}-12-26")] *= 0.5
        d[(dates >= f"{year}-12-27") & (dates <= f"{year}-12-31")] *= 1.3
    return d


def build_marketing_and_orders(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates = pd.date_range(START, END, freq="D")
    demand = demand_index(dates)
    year_frac_2025 = np.clip((dates - pd.Timestamp("2025-01-01")).days / 365, 0, 1)
    flight_keys = np.asarray((dates - START).days // 14)
    unique_flights = np.unique(flight_keys)

    daily_rows, order_frames = [], []
    for channel, campaign, s0, r0, beta, cpm, ctr, aov, repeat_share, launch in CAMPAIGNS:
        live = np.ones(len(dates), dtype=bool) if launch is None else dates >= pd.Timestamp(launch)

        # Spend: partly follows demand (marketers push budget in Q4), plus fortnightly budget
        # "flights" decided independently of demand, plus day-to-day noise.
        plan = rng.uniform(0.65, 1.40, len(unique_flights))
        spend = (s0 * demand ** 0.5 * plan[flight_keys]
                 * rng.lognormal(0, 0.12, len(dates)) * (1 + 0.08 * year_frac_2025))
        spend = np.round(spend * live, 2)

        # Response curve: conversions = k * spend^beta * demand * efficiency.
        k = (r0 * s0 / aov) / s0 ** beta
        efficiency = np.ones(len(dates))
        if campaign == "Search - Generic":
            efficiency *= 1 - 0.18 * year_frac_2025  # more competition, rising cost per click
        if launch is not None:
            days_live = np.clip((dates - pd.Timestamp(launch)).days, 0, None)
            efficiency *= 0.7 + 0.5 * np.clip(days_live / 365, 0, 1)  # learns and improves
        expected_conv = k * spend ** beta * demand * efficiency

        impressions = rng.poisson(spend / cpm * 1000 * rng.lognormal(0, 0.08, len(dates)))
        clicks = rng.binomial(impressions, np.clip(ctr * rng.lognormal(0, 0.10, len(dates)), 0, 1))
        conversions = np.minimum(rng.poisson(expected_conv), clicks)

        # One order row per conversion, so daily revenue and order-level data agree exactly.
        idx = np.repeat(np.arange(len(dates)), conversions)
        values = np.round(aov * rng.lognormal(-0.06, 0.35, len(idx)), 2)
        orders = pd.DataFrame({
            "order_date": dates[idx],
            "channel": channel,
            "campaign": campaign,
            "order_value": values,
            "is_returning_draw": rng.random(len(idx)) < repeat_share,
        })
        order_frames.append(orders)
        revenue = np.bincount(idx, weights=values, minlength=len(dates))

        daily_rows.append(pd.DataFrame({
            "date": dates, "channel": channel, "campaign": campaign, "spend": spend,
            "impressions": impressions, "clicks": clicks, "conversions": conversions,
            "revenue": np.round(revenue, 2),
        })[live])

    marketing = pd.concat(daily_rows, ignore_index=True)
    orders = pd.concat(order_frames, ignore_index=True).sort_values("order_date", kind="stable")
    return marketing, orders.reset_index(drop=True)


def assign_customers(orders: pd.DataFrame, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Give each order a customer: either a new one, or a returning one chosen by loyalty and recency."""
    n_orders = len(orders)
    customer_ids = np.empty(n_orders, dtype=np.int64)
    loyalty = rng.gamma(0.6, 1.0, n_orders)          # pre-drawn; only the first n are in use
    last_order = np.zeros(n_orders, dtype=np.int64)  # day number of each customer's latest order
    n_customers = 0
    first = np.zeros(n_orders, dtype=bool)

    day_num = (orders["order_date"] - START).dt.days.to_numpy()
    returning_draw = orders["is_returning_draw"].to_numpy()
    boundaries = np.flatnonzero(np.r_[True, day_num[1:] != day_num[:-1], True])

    for start, end in zip(boundaries[:-1], boundaries[1:]):
        today = day_num[start]
        rows = np.arange(start, end)
        existing = n_customers
        ret = rows[returning_draw[rows]] if existing > 50 else rows[:0]
        new = np.setdiff1d(rows, ret)

        if len(ret):
            # Loyal customers who bought recently are the most likely to come back.
            w = loyalty[:existing] * np.exp(-(today - last_order[:existing]) / 200)
            picks = rng.choice(existing, size=len(ret), p=w / w.sum())
            customer_ids[ret] = picks
            last_order[picks] = today
        if len(new):
            ids = np.arange(n_customers, n_customers + len(new))
            customer_ids[new] = ids
            last_order[ids] = today
            first[new] = True
            n_customers += len(new)

    orders = orders.drop(columns="is_returning_draw")
    orders.insert(0, "order_id", [f"O{n:06d}" for n in range(1, len(orders) + 1)])
    orders.insert(2, "customer_id", [f"C{c + 1:05d}" for c in customer_ids])
    orders["is_new_customer"] = first

    customers = orders.loc[first, ["customer_id", "order_date", "channel"]].rename(
        columns={"order_date": "first_order_date", "channel": "acquisition_channel"})
    return orders, customers.reset_index(drop=True)


def build_ab_tests(rng: np.random.Generator) -> pd.DataFrame:
    experiments = [
        # name, description, start, days, sessions per arm per day, control CVR, true relative lift, AOV
        ("one_page_checkout", "Replace the 3-step checkout with a single page", "2025-10-06", 28, 3800, 0.028, 0.09, 80),
        ("homepage_hero_video", "Autoplay video in the homepage hero banner", "2025-06-02", 21, 3200, 0.024, 0.01, 78),
    ]
    rows = []
    for name, desc, start, days, sessions, cvr, lift, aov in experiments:
        for d in pd.date_range(start, periods=days, freq="D"):
            for variant, rate in (("control", cvr), ("variant", cvr * (1 + lift))):
                s = rng.poisson(sessions)
                c = rng.binomial(s, rate)
                rows.append((name, desc, d, variant, s, c, round(float(aov * c * rng.lognormal(0, 0.05)), 2)))
    return pd.DataFrame(rows, columns=["experiment", "description", "date", "group", "sessions", "conversions", "revenue"])


def main() -> None:
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(exist_ok=True)
    marketing, orders = build_marketing_and_orders(rng)
    orders, customers = assign_customers(orders, rng)
    ab = build_ab_tests(rng)

    marketing.to_csv(DATA_DIR / "marketing_daily.csv", index=False, date_format="%Y-%m-%d")
    orders.to_csv(DATA_DIR / "orders.csv", index=False, date_format="%Y-%m-%d")
    customers.to_csv(DATA_DIR / "customers.csv", index=False, date_format="%Y-%m-%d")
    ab.to_csv(DATA_DIR / "ab_tests.csv", index=False, date_format="%Y-%m-%d")
    print(f"marketing_daily: {len(marketing):,} rows | orders: {len(orders):,} | "
          f"customers: {len(customers):,} | ab_tests: {len(ab):,}")


if __name__ == "__main__":
    main()
