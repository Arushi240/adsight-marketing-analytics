"""Draw the static charts shown in README.md (saved to docs/images/).

Run:  python scripts/make_readme_charts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adsight import abtest, budget, customers, forecast  # noqa: E402
from adsight.data import load_all  # noqa: E402

OUT = ROOT / "docs" / "images"
MARGIN = 0.45

# Palette: validated categorical slots, in fixed order, plus text and neutral inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
RED = "#ec4647"
TEXT, TEXT2, GRID, MUTED = "#191919", "#666666", "#e6e6e6", "#b8b8b8"
BLUES = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlesize": 13, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.titlepad": 26, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "xtick.color": TEXT2, "ytick.color": TEXT2, "xtick.labelsize": 9,
    "ytick.labelsize": 9, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "legend.frameon": False, "axes.axisbelow": True, "legend.fontsize": 9,
})

euro = FuncFormatter(lambda x, _: f"€{x / 1000:,.0f}k" if abs(x) >= 1000 else f"€{x:,.0f}")


def subtitle(ax, text):
    ax.text(0, 1.035, text, transform=ax.transAxes, color=TEXT2, fontsize=9.5, va="bottom")


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)
    print("wrote", name)


def chart_forecast(m):
    fc = forecast.forecast_revenue(m)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(fc.history["week"], fc.history["actual"], color=BLUE, lw=2, label="Actual")
    ax.fill_between(fc.forecast["week"], fc.forecast["lower"], fc.forecast["upper"], color=ORANGE, alpha=0.18, lw=0,
                    label="80% range")
    ax.plot(fc.forecast["week"], fc.forecast["forecast"], color=ORANGE, lw=2, label="Forecast")
    ax.yaxis.set_major_formatter(euro)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", ncol=3)
    ax.set_ylim(0, None)
    ax.set_title("Weekly revenue, 2024 to 2025, with a 13-week forecast")
    subtitle(ax, f"Black Friday and Christmas peaks are clear. Back-test error on unseen weeks: {fc.mape:.1f}%.")
    save(fig, "forecast.png")


def chart_marginal_return(plan):
    p = plan.sort_values("marginal_roas_now")
    be = 1 / MARGIN
    fig, ax = plt.subplots(figsize=(9, 4.2))
    colors = [BLUE if v >= be else MUTED for v in p["marginal_roas_now"]]
    ax.barh(p["campaign"], p["marginal_roas_now"], color=colors, height=0.6)
    for y, v in enumerate(p["marginal_roas_now"]):
        ax.text(v + 0.06, y, f"€{v:.2f}", va="center", fontsize=9, color=TEXT)
    ax.axvline(be, color=TEXT, lw=1.2, ls="--")
    ax.text(be + 0.05, len(p) - 0.45, f"Break-even €{be:.2f}", fontsize=9, color=TEXT)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Revenue from the next €1 of spend")
    ax.set_title("Where the next euro earns most")
    subtitle(ax, "Grey bars return less than the margin needed to break even (45% gross margin).")
    save(fig, "marginal_return.png")


def chart_reallocation(plan):
    p = plan.sort_values("change_pct")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    colors = [BLUE if v >= 0 else RED for v in p["change_pct"]]
    ax.barh(p["campaign"], p["change_pct"], color=colors, height=0.6)
    for y, (v, s) in enumerate(zip(p["change_pct"], p["recommended_spend"])):
        ax.text(v + (1.2 if v >= 0 else -1.2), y, f"{v:+.0f}%  (€{s:,.0f}/wk)", va="center",
                ha="left" if v >= 0 else "right", fontsize=9, color=TEXT)
    ax.axvline(0, color=TEXT2, lw=1)
    ax.set_xlim(-62, 62)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:+.0f}%" if x else "0%"))
    ax.grid(axis="y", visible=False)
    gain = plan["expected_revenue"].sum() / plan["current_revenue"].sum() - 1
    ax.set_title("Recommended budget shift, same total spend")
    subtitle(ax, f"Expected revenue +{gain * 100:.1f}%. The report keeps TikTok level while it is tested.")
    save(fig, "budget_reallocation.png")


def chart_response_curves(curves, plan):
    pick = [("Shopping - All Products", "Shopping", BLUE), ("Search - Generic", "Generic search", ORANGE),
            ("Display - Programmatic", "Display", AQUA)]
    by = {c.campaign: c for c in curves}
    rows = plan.set_index("campaign")
    fig, ax = plt.subplots(figsize=(9, 4.4))
    for name, label, color in pick:
        pts = budget.curve_points(by[name], 0.2, 1.8)
        ax.plot(pts["spend"], pts["revenue"], color=color, lw=2)
        cur = rows.loc[name]
        ax.scatter([cur.current_spend], [cur.current_revenue], s=60, color=color, edgecolor="white", lw=2, zorder=3)
        ax.text(pts["spend"].iloc[-1] + 60, pts["revenue"].iloc[-1], label, va="center", fontsize=9.5, color=TEXT)
    ax.xaxis.set_major_formatter(euro)
    ax.yaxis.set_major_formatter(euro)
    ax.set_xlim(0, ax.get_xlim()[1] * 1.12)
    ax.set_ylim(0, None)
    ax.set_xlabel("Weekly spend")
    ax.set_ylabel("Weekly revenue")
    ax.set_title("Diminishing returns: revenue response curves")
    subtitle(ax, "Dots mark current spend. A flatter curve means each extra euro earns less.")
    save(fig, "response_curves.png")


def chart_segments(orders):
    s = customers.segment_summary(customers.rfm(orders))
    x = np.arange(len(s))
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.bar(x - 0.2, s["share_of_customers_%"], width=0.38, color=BLUE, label="Share of customers")
    ax.bar(x + 0.2, s["share_of_revenue_%"], width=0.38, color=ORANGE, label="Share of revenue")
    for i, (c, r) in enumerate(zip(s["share_of_customers_%"], s["share_of_revenue_%"])):
        ax.text(i - 0.2, c + 0.5, f"{c:.0f}%", ha="center", fontsize=8.5, color=TEXT)
        ax.text(i + 0.2, r + 0.5, f"{r:.0f}%", ha="center", fontsize=8.5, color=TEXT)
    ax.set_xticks(x, s["segment"])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right")
    ax.set_title("Customer segments (RFM): who drives revenue")
    subtitle(ax, "Champions are 5% of customers but 17% of revenue; at-risk customers hold 23%.")
    save(fig, "segments.png")


def chart_ltv_cac(orders, custs, m):
    t = customers.ltv_vs_cac(orders, custs, m, gross_margin=MARGIN).sort_values("LTV_to_CAC")
    fig, ax = plt.subplots(figsize=(9, 3.8))
    colors = [BLUE if v >= 1 else MUTED for v in t["LTV_to_CAC"]]
    ax.barh(t["channel"], t["LTV_to_CAC"], color=colors, height=0.6)
    for y, (v, cac) in enumerate(zip(t["LTV_to_CAC"], t["CAC"])):
        ax.text(max(v, 1) + 0.03, y, f"{v:.2f}×   (CAC €{cac:.0f})", va="center", fontsize=9, color=TEXT)
    ax.axvline(1, color=TEXT, lw=1.2, ls="--")
    ax.text(1.02, len(t) - 0.45, "Pays back", fontsize=9, color=TEXT)
    ax.set_xlim(0, t["LTV_to_CAC"].max() * 1.35)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Profit from a new customer's first 180 days ÷ cost to acquire them")
    ax.set_title("Are new customers worth what they cost?")
    subtitle(ax, "Grey: channels whose new customers do not pay back their acquisition cost within six months.")
    save(fig, "ltv_cac.png")


def chart_cohorts(orders):
    c = customers.cohort_retention(orders, max_months=12).drop(columns=["cohort_size", 0])
    c = c.dropna(how="all")
    data = c.to_numpy(dtype=float)
    fig, ax = plt.subplots(figsize=(9, 6.4))
    im = ax.imshow(np.ma.masked_invalid(data), cmap=BLUES, aspect="auto", vmin=0, vmax=np.nanmax(data))
    for (i, j), v in np.ndenumerate(data):
        if not np.isnan(v):
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7,
                    color="white" if v > np.nanmax(data) * 0.55 else TEXT)
    ax.set_xticks(range(data.shape[1]), [str(x) for x in c.columns])
    ax.set_yticks(range(data.shape[0]), c.index)
    ax.tick_params(axis="y", labelsize=8)
    ax.grid(False)
    ax.set_xlabel("Months since first order")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.outline.set_visible(False)
    cb.set_label("% of cohort ordering again", color=TEXT2)
    ax.set_title("Cohort retention")
    subtitle(ax, "Each row is the month a group of customers first bought. Blank cells are in the future.")
    save(fig, "cohort_retention.png")


def chart_ab(ab):
    fig, ax = plt.subplots(figsize=(9, 4))
    for exp, color, label in [("one_page_checkout", BLUE, "One-page checkout"),
                              ("homepage_hero_video", ORANGE, "Homepage hero video")]:
        cum = abtest.cumulative_lift(ab, exp)
        day = np.arange(1, len(cum) + 1)
        ax.plot(day, cum["relative_lift"], color=color, lw=2)
        r = abtest.analyse_experiment(ab, exp)
        verdict = "significant" if r.significant else "not significant"
        ax.text(day[-1] + 0.4, cum["relative_lift"].iloc[-1], f"{label}\n{r.relative_lift:+.1f}%, {verdict}",
                va="center", fontsize=9, color=TEXT)
    ax.axhline(0, color=TEXT2, lw=1)
    ax.set_xlim(1, 34)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}%" if v else "0%"))
    ax.set_xlabel("Day of test")
    ax.set_ylabel("Cumulative conversion lift")
    ax.grid(axis="x", visible=False)
    ax.set_title("A/B tests: how the measured lift settled over time")
    subtitle(ax, "Early results swing widely, which is why a test's length is fixed before it starts.")
    save(fig, "ab_tests.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load_all()
    m = d["marketing"]
    curves = budget.fit_response_curves(m)
    plan = budget.optimise_budget(curves, 0, 30)
    chart_forecast(m)
    chart_marginal_return(plan)
    chart_reallocation(plan)
    chart_response_curves(curves, plan)
    chart_segments(d["orders"])
    chart_ltv_cac(d["orders"], d["customers"], m)
    chart_cohorts(d["orders"])
    chart_ab(d["ab_tests"])


if __name__ == "__main__":
    main()
