"""Budget allocation: response curves per campaign and an optimiser.

Step 1, response curves (a simple "marketing mix model"):
    For each campaign, regress log(weekly revenue) on log(weekly spend),
    controlling for trend, seasonality and peak weeks. The coefficient on
    log(spend) is the elasticity: "a 10% increase in spend gives about
    elasticity x 10% more revenue". An elasticity below 1 means diminishing
    returns, so each extra euro earns less than the one before.

Step 2, optimisation:
    Choose weekly spend per campaign to maximise total predicted revenue for a
    fixed total budget, with guardrails that stop any campaign moving more than
    a set percentage. Guardrails matter because the curves are only reliable
    near the spend levels we have actually observed.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize

from .forecast import design


@dataclass
class ResponseCurve:
    channel: str
    campaign: str
    elasticity: float
    elasticity_se: float
    scale: float               # A in revenue = A * spend ^ elasticity (weekly)
    current_spend: float       # average weekly spend over the calibration window
    current_revenue: float     # average weekly revenue over the calibration window
    r_squared: float

    def revenue(self, spend):
        return self.scale * np.power(np.maximum(spend, 0), self.elasticity)

    def marginal_roas(self, spend):
        """Extra revenue from the next euro of spend."""
        return self.elasticity * self.scale * np.power(np.maximum(spend, 1e-9), self.elasticity - 1)


def weekly_by_campaign(marketing: pd.DataFrame) -> pd.DataFrame:
    w = (marketing.groupby([pd.Grouper(key="date", freq="W-SUN"), "channel", "campaign"])[["spend", "revenue"]]
         .sum().reset_index())
    last_full_week = w["date"].max() if marketing["date"].max().weekday() == 6 else w["date"].max() - pd.Timedelta(weeks=1)
    return w[w["date"] <= last_full_week]


def fit_response_curves(marketing: pd.DataFrame, calibration_weeks: int = 52) -> list[ResponseCurve]:
    weekly = weekly_by_campaign(marketing)
    origin = weekly["date"].min()
    curves = []
    for (channel, campaign), g in weekly.groupby(["channel", "campaign"]):
        g = g[(g["spend"] > 0) & (g["revenue"] > 0)].set_index("date").sort_index()
        X = design(g.index, origin)
        X["log_spend"] = np.log(g["spend"])
        model = sm.OLS(np.log(g["revenue"]), X).fit()
        beta = float(np.clip(model.params["log_spend"], 0.05, 0.98))
        recent = g.tail(calibration_weeks)
        cur_spend, cur_rev = recent["spend"].mean(), recent["revenue"].mean()
        curves.append(ResponseCurve(
            channel=channel, campaign=campaign, elasticity=beta,
            elasticity_se=float(model.bse["log_spend"]),
            scale=cur_rev / cur_spend ** beta,
            current_spend=cur_spend, current_revenue=cur_rev, r_squared=float(model.rsquared),
        ))
    return curves


def optimise_budget(curves: list[ResponseCurve], budget_change_pct: float = 0.0,
                    max_shift_pct: float = 30.0) -> pd.DataFrame:
    """Recommend weekly spend per campaign.

    budget_change_pct: change to the total weekly budget, e.g. -10 or +20.
    max_shift_pct: no campaign may move more than this % from its (scaled) current spend.
    """
    cur = np.array([c.current_spend for c in curves])
    total = cur.sum() * (1 + budget_change_pct / 100)
    base = cur * total / cur.sum()                        # current mix, scaled to the new total
    m = max_shift_pct / 100
    bounds = [(b * (1 - m), b * (1 + m)) for b in base]

    def neg_revenue(s):
        return -sum(c.revenue(x) for c, x in zip(curves, s))

    def neg_grad(s):
        return -np.array([c.marginal_roas(x) for c, x in zip(curves, s)])

    res = minimize(neg_revenue, base, jac=neg_grad, method="SLSQP", bounds=bounds,
                   constraints=[{"type": "eq", "fun": lambda s: s.sum() - total, "jac": lambda s: np.ones_like(s)}],
                   options={"maxiter": 500, "ftol": 1e-10})
    rec = res.x if res.success else base

    rows = []
    for c, s_cur, s_base, s_rec in zip(curves, cur, base, rec):
        rows.append({
            "channel": c.channel,
            "campaign": c.campaign,
            "elasticity": c.elasticity,
            "current_spend": s_cur,
            "recommended_spend": s_rec,
            "change_pct": (s_rec - s_cur) / s_cur * 100,
            "current_revenue": c.revenue(s_cur),
            "expected_revenue": c.revenue(s_rec),
            "current_roas": c.revenue(s_cur) / s_cur,
            "marginal_roas_now": c.marginal_roas(s_cur),
            "marginal_roas_after": c.marginal_roas(s_rec),
        })
    return pd.DataFrame(rows).sort_values("change_pct", ascending=False).reset_index(drop=True)


def curve_points(curve: ResponseCurve, lo: float = 0.2, hi: float = 2.0, n: int = 60) -> pd.DataFrame:
    spend = np.linspace(curve.current_spend * lo, curve.current_spend * hi, n)
    return pd.DataFrame({"campaign": curve.campaign, "spend": spend, "revenue": curve.revenue(spend)})
