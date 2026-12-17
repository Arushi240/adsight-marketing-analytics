"""Marketing KPI definitions and aggregation.

Every ratio is computed from summed totals (never by averaging daily ratios),
which is the correct way to aggregate rates such as CPA and ROAS.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SUM_COLS = ["spend", "impressions", "clicks", "conversions", "revenue"]

# name -> (numerator, denominator, scale, description)
RATIOS = {
    "CTR": ("clicks", "impressions", 100, "Click-through rate (%): clicks / impressions"),
    "CPC": ("spend", "clicks", 1, "Cost per click (EUR): spend / clicks"),
    "CVR": ("conversions", "clicks", 100, "Conversion rate (%): orders / clicks"),
    "CPA": ("spend", "conversions", 1, "Cost per acquisition (EUR): spend / orders"),
    "ROAS": ("revenue", "spend", 1, "Return on ad spend: revenue / spend"),
    "AOV": ("revenue", "conversions", 1, "Average order value (EUR): revenue / orders"),
}


def safe_div(num, den):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / den, np.nan)


def add_ratios(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for name, (num, den, scale, _) in RATIOS.items():
        out[name] = safe_div(out[num], out[den]) * scale
    return out


def summarise(df: pd.DataFrame, by: list[str] | None = None, freq: str | None = None) -> pd.DataFrame:
    """Sum the base metrics by the given columns and/or time frequency, then add the ratios."""
    keys = list(by or [])
    if freq:
        keys = [pd.Grouper(key="date", freq=freq)] + keys
    if keys:
        agg = df.groupby(keys, observed=True)[SUM_COLS].sum().reset_index()
    else:
        agg = df[SUM_COLS].sum().to_frame().T
    return add_ratios(agg)


def totals(df: pd.DataFrame) -> dict[str, float]:
    return summarise(df).iloc[0].to_dict()


def period_comparison(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict[str, tuple[float, float, float]]:
    """Compare [start, end] with the period of equal length just before it.

    Returns metric -> (current, previous, percentage change).
    """
    length = end - start + pd.Timedelta(days=1)
    cur = df[(df["date"] >= start) & (df["date"] <= end)]
    prev = df[(df["date"] >= start - length) & (df["date"] < start)]
    c, p = totals(cur), totals(prev) if len(prev) else {}
    result = {}
    for metric in SUM_COLS + list(RATIOS):
        cv, pv = c.get(metric, np.nan), p.get(metric, np.nan)
        change = (cv - pv) / pv * 100 if pv and not np.isnan(pv) else np.nan
        result[metric] = (cv, pv, change)
    return result
