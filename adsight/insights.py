"""Turn the analysis results into plain-English findings for a manager.

These are rule-based: each finding is a template filled with numbers from the
analysis, so every sentence can be traced back to a calculation.
"""
from __future__ import annotations

import pandas as pd

from .abtest import TestResult
from .forecast import ForecastResult
from .kpis import summarise


def eur(x: float) -> str:
    return f"€{x:,.0f}"


def generate(marketing: pd.DataFrame, budget: pd.DataFrame, ltv: pd.DataFrame,
             segments: pd.DataFrame, tests: dict[str, TestResult], fc: ForecastResult) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []

    # 1. Year on year
    yearly = summarise(marketing.assign(year=marketing["date"].dt.year), by=["year"]).set_index("year")
    if {2024, 2025} <= set(yearly.index):
        a, b = yearly.loc[2024], yearly.loc[2025]
        findings.append((
            f"Revenue grew {(b.revenue / a.revenue - 1) * 100:.0f}% in 2025, but ad spend grew {(b.spend / a.spend - 1) * 100:.0f}%",
            f"Attributed revenue was {eur(b.revenue)} in 2025 against {eur(a.revenue)} in 2024. ROAS moved from "
            f"{a.ROAS:.2f} to {b.ROAS:.2f} and CPA from {eur(a.CPA)} to {eur(b.CPA)}.",
        ))

    # 2. Rising costs
    camp_year = summarise(marketing.assign(year=marketing["date"].dt.year), by=["campaign", "year"])
    piv = camp_year.pivot(index="campaign", columns="year", values="CPA").dropna()
    if {2024, 2025} <= set(piv.columns):
        change = (piv[2025] / piv[2024] - 1) * 100
        worst = change.idxmax()
        findings.append((
            f"{worst} is getting more expensive: CPA up {change.max():.0f}% year on year",
            f"Cost per order rose from {eur(piv.loc[worst, 2024])} to {eur(piv.loc[worst, 2025])}. Check auction "
            "competition, keyword match types and landing-page conversion before adding budget here.",
        ))

    # 3. Budget reallocation
    gain = budget["expected_revenue"].sum() - budget["current_revenue"].sum()
    pct = gain / budget["current_revenue"].sum() * 100
    up, down = budget.iloc[0], budget.iloc[-1]
    findings.append((
        f"Moving budget between campaigns could add about {eur(gain * 52)} revenue a year (+{pct:.1f}%) at the same total spend",
        f"Biggest increase: {up.campaign} ({up.change_pct:+.0f}%), where the next euro still returns "
        f"{eur(up.marginal_roas_now * 100)} per €100. Biggest cut: {down.campaign} ({down.change_pct:+.0f}%), where the next "
        f"€100 returns only {eur(down.marginal_roas_now * 100)}.",
    ))

    # 4. Customer value vs acquisition cost
    best, worst = ltv.iloc[0], ltv.iloc[-1]
    findings.append((
        f"{best.channel} brings the most valuable customers for their cost (LTV:CAC {best.LTV_to_CAC:.1f}); "
        f"{worst.channel} the least ({worst.LTV_to_CAC:.1f})",
        "LTV here is gross profit from a customer's first 180 days; CAC is channel spend per new customer. "
        "A ratio below 1 means the channel loses money on new customers in their first six months.",
    ))

    # 5. Customers at risk
    seg = segments.set_index("segment")
    if "At risk" in seg.index:
        r = seg.loc["At risk"]
        findings.append((
            f"{int(r.customers):,} valuable customers are at risk of lapsing ({r['share_of_revenue_%']:.0f}% of lifetime revenue)",
            "They have bought often or spent a lot but not ordered recently. A win-back email costs far less than "
            "acquiring a new customer through paid media.",
        ))

    # 6. Experiments
    for name, t in tests.items():
        findings.append((
            f"Experiment '{name}': {t.relative_lift:+.1f}% conversion lift (p = {t.p_value:.3f})",
            t.verdict + f" 95% confidence interval for the lift: {t.lift_ci_low:+.1f}% to {t.lift_ci_high:+.1f}%.",
        ))

    # 7. Forecast
    total = fc.forecast["forecast"].sum()
    findings.append((
        f"Forecast: about {eur(total)} revenue over the next {len(fc.forecast)} weeks",
        f"Weekly 80% range {eur(fc.forecast['lower'].min())} to {eur(fc.forecast['upper'].max())}. The model was "
        f"{100 - fc.mape:.0f}% accurate (MAPE {fc.mape:.1f}%) on the last 13 weeks it was not trained on, "
        "and assumes spend continues at a similar level.",
    ))
    return findings
