"""A/B test analysis: two-proportion z-test, confidence intervals and sample-size planning."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class TestResult:
    control_sessions: int
    control_conversions: int
    variant_sessions: int
    variant_conversions: int
    control_rate: float
    variant_rate: float
    relative_lift: float          # %
    lift_ci_low: float            # % (relative)
    lift_ci_high: float           # %
    p_value: float
    significant: bool
    required_per_group: int       # sessions per group needed to detect the observed lift with 80% power

    @property
    def verdict(self) -> str:
        if self.significant and self.relative_lift > 0:
            return "Ship it: the variant is better, and the result is statistically significant."
        if self.significant:
            return "Do not ship: the variant is significantly worse."
        if self.control_sessions < self.required_per_group:
            return "Inconclusive: the test is too small to detect a lift this size. Run longer or test a bolder change."
        return "No meaningful difference: keep the control (simpler) and test something else."


def two_proportion_test(c_n: int, c_x: int, v_n: int, v_x: int, alpha: float = 0.05) -> TestResult:
    p1, p2 = c_x / c_n, v_x / v_n
    pooled = (c_x + v_x) / (c_n + v_n)
    se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / c_n + 1 / v_n))
    z = (p2 - p1) / se_pooled
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))

    # Confidence interval for the absolute difference (unpooled SE), shown relative to control.
    se = np.sqrt(p1 * (1 - p1) / c_n + p2 * (1 - p2) / v_n)
    zc = stats.norm.ppf(1 - alpha / 2)
    diff = p2 - p1
    return TestResult(
        control_sessions=c_n, control_conversions=c_x, variant_sessions=v_n, variant_conversions=v_x,
        control_rate=p1, variant_rate=p2,
        relative_lift=diff / p1 * 100,
        lift_ci_low=(diff - zc * se) / p1 * 100,
        lift_ci_high=(diff + zc * se) / p1 * 100,
        p_value=float(p_value), significant=bool(p_value < alpha),
        required_per_group=sample_size(p1, abs(diff / p1) if diff else 0.01, alpha=alpha),
    )


def sample_size(baseline: float, relative_mde: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Sessions per group needed to detect a relative lift of `relative_mde` (e.g. 0.05 = 5%)."""
    p1, p2 = baseline, baseline * (1 + relative_mde)
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    pbar = (p1 + p2) / 2
    n = (za * np.sqrt(2 * pbar * (1 - pbar)) + zb * np.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return int(np.ceil(n))


def analyse_experiment(ab: pd.DataFrame, experiment: str) -> TestResult:
    e = ab[ab["experiment"] == experiment].groupby("group")[["sessions", "conversions"]].sum()
    return two_proportion_test(int(e.loc["control", "sessions"]), int(e.loc["control", "conversions"]),
                               int(e.loc["variant", "sessions"]), int(e.loc["variant", "conversions"]))


def cumulative_lift(ab: pd.DataFrame, experiment: str) -> pd.DataFrame:
    """Day-by-day cumulative conversion rates: shows why stopping a test early is risky."""
    e = ab[ab["experiment"] == experiment].pivot_table(index="date", columns="group",
                                                       values=["sessions", "conversions"], aggfunc="sum").cumsum()
    out = pd.DataFrame(index=e.index)
    out["control_rate"] = e[("conversions", "control")] / e[("sessions", "control")] * 100
    out["variant_rate"] = e[("conversions", "variant")] / e[("sessions", "variant")] * 100
    out["relative_lift"] = (out["variant_rate"] / out["control_rate"] - 1) * 100
    out["p_value"] = [
        two_proportion_test(int(e.loc[d, ("sessions", "control")]), int(e.loc[d, ("conversions", "control")]),
                            int(e.loc[d, ("sessions", "variant")]), int(e.loc[d, ("conversions", "variant")])).p_value
        for d in e.index
    ]
    return out.reset_index()
