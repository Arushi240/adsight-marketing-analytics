"""Customer analytics: RFM segmentation, cohort retention, and LTV vs acquisition cost."""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_ORDER = ["Champions", "Loyal", "Promising", "New", "Needs attention", "At risk", "Lost"]
SEGMENT_ACTIONS = {
    "Champions": "Reward and ask for reviews and referrals; early access to new ranges.",
    "Loyal": "Upsell and cross-sell with personalised email; loyalty perks.",
    "Promising": "Recent repeat buyers: nudge toward a third order with a tailored offer.",
    "New": "Strong onboarding flow: care guides, second-order incentive within 30 days.",
    "Needs attention": "Mid-value, fading: re-engagement email with bestsellers.",
    "At risk": "Valuable customers going quiet: win-back offer before they are lost.",
    "Lost": "Low-cost reactivation only; exclude from paid retargeting to save budget.",
}


def rfm(orders: pd.DataFrame, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    """Recency (days since last order), Frequency (orders), Monetary (total spend) per customer."""
    as_of = as_of or orders["order_date"].max() + pd.Timedelta(days=1)
    g = orders.groupby("customer_id").agg(
        last_order=("order_date", "max"),
        frequency=("order_id", "count"),
        monetary=("order_value", "sum"),
    )
    g["recency_days"] = (as_of - g["last_order"]).dt.days
    # Recency score 1-5 by quintile (5 = most recent). Ranking first breaks ties evenly.
    g["R"] = pd.qcut(g["recency_days"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    g["M"] = pd.qcut(g["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    # Most customers buy once, so frequency quintiles would be meaningless: use clear bands instead.
    g["F"] = np.select([g["frequency"] >= 5, g["frequency"] >= 3, g["frequency"] == 2], [5, 4, 3], 1)
    g["segment"] = g.apply(_segment, axis=1)
    return g.reset_index()


def _segment(row) -> str:
    r, f, m = row["R"], row["F"], row["M"]
    if r >= 4 and f >= 4:
        return "Champions"
    if r >= 3 and f >= 4:
        return "Loyal"
    if r >= 4 and f == 3:
        return "Promising"
    if r >= 4 and f == 1:
        return "New"
    if r <= 2 and (f >= 3 or m >= 4):
        return "At risk"
    if r <= 2:
        return "Lost"
    return "Needs attention"


def segment_summary(rfm_table: pd.DataFrame) -> pd.DataFrame:
    s = rfm_table.groupby("segment").agg(
        customers=("customer_id", "count"),
        avg_recency_days=("recency_days", "mean"),
        avg_orders=("frequency", "mean"),
        avg_value=("monetary", "mean"),
        total_value=("monetary", "sum"),
    )
    s["share_of_customers_%"] = s["customers"] / s["customers"].sum() * 100
    s["share_of_revenue_%"] = s["total_value"] / s["total_value"].sum() * 100
    s["recommended_action"] = s.index.map(SEGMENT_ACTIONS)
    return s.reindex([x for x in SEGMENT_ORDER if x in s.index]).reset_index()


def cohort_retention(orders: pd.DataFrame, max_months: int = 12) -> pd.DataFrame:
    """% of each monthly acquisition cohort who ordered again N months after their first order."""
    o = orders[["customer_id", "order_date"]].copy()
    o["order_month"] = o["order_date"].dt.to_period("M")
    o["cohort"] = o.groupby("customer_id")["order_month"].transform("min")
    o["months_since"] = (o["order_month"] - o["cohort"]).apply(lambda x: x.n)
    active = o.drop_duplicates(["customer_id", "months_since"])
    counts = active.pivot_table(index="cohort", columns="months_since", values="customer_id", aggfunc="count")
    sizes = counts[0]
    table = counts.div(sizes, axis=0) * 100
    table = table.loc[:, [c for c in table.columns if c <= max_months]]
    # Blank out cells that are in the future relative to the data end.
    last = o["order_month"].max()
    for cohort in table.index:
        for m in table.columns:
            if cohort + m > last:
                table.loc[cohort, m] = np.nan
    table.index = table.index.astype(str)
    table.insert(0, "cohort_size", sizes.values)
    return table


def ltv_vs_cac(orders: pd.DataFrame, customers: pd.DataFrame, marketing: pd.DataFrame,
               window_days: int = 180, gross_margin: float = 0.45) -> pd.DataFrame:
    """Compare what a new customer is worth (gross profit in their first N days) with what it cost to acquire them.

    Only customers acquired at least `window_days` before the data ends are counted,
    so every customer has had the same time to buy again.
    """
    end = orders["order_date"].max()
    eligible = customers[customers["first_order_date"] <= end - pd.Timedelta(days=window_days)]
    o = orders.merge(eligible[["customer_id", "first_order_date", "acquisition_channel"]], on="customer_id")
    o = o[o["order_date"] <= o["first_order_date"] + pd.Timedelta(days=window_days)]
    value = o.groupby("acquisition_channel").agg(revenue=("order_value", "sum"), orders=("order_id", "count"))
    value["new_customers"] = eligible.groupby("acquisition_channel").size()

    # CAC over the same acquisition window: channel spend / new customers it acquired.
    cutoff = end - pd.Timedelta(days=window_days)
    spend = marketing[marketing["date"] <= cutoff].groupby("channel")["spend"].sum()
    value["spend"] = spend
    value["CAC"] = value["spend"] / value["new_customers"]
    value[f"LTV_{window_days}d"] = value["revenue"] / value["new_customers"] * gross_margin
    value["orders_per_customer"] = value["orders"] / value["new_customers"]
    value["LTV_to_CAC"] = value[f"LTV_{window_days}d"] / value["CAC"]
    return value.reset_index().rename(columns={"acquisition_channel": "channel"}).sort_values("LTV_to_CAC", ascending=False)
