"""AdSight: marketing performance analytics and budget decision support.

Run:  streamlit run app.py
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from adsight import abtest, budget, customers, forecast, insights, kpis, sql
from adsight.data import load_all

st.set_page_config(page_title="AdSight | Marketing analytics", page_icon="📊", layout="wide")

CHANNEL_COLORS = {
    "Paid Search": "#2563eb", "Shopping": "#0891b2", "Paid Social": "#7c3aed",
    "TikTok": "#db2777", "Display": "#ea580c", "Email": "#16a34a",
}
EUR = "€%,.0f"


# ---------------------------------------------------------------- cached work
@st.cache_data
def get_data():
    return load_all()


@st.cache_data
def get_forecast(marketing):
    return forecast.forecast_revenue(marketing)


@st.cache_data
def get_curves(marketing):
    return budget.fit_response_curves(marketing)


@st.cache_data
def get_customer_tables(orders, customers_df, marketing, margin):
    r = customers.rfm(orders)
    return (r, customers.segment_summary(r), customers.cohort_retention(orders),
            customers.ltv_vs_cac(orders, customers_df, marketing, gross_margin=margin))


@st.cache_resource
def get_sql(_data):
    return sql.connect(_data)


data = get_data()
mkt_all, orders, customers_df, ab = data["marketing"], data["orders"], data["customers"], data["ab_tests"]

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("📊 AdSight")
    st.caption("Marketing performance analytics and budget decision support for **Hearth & Oak**, "
               "a fictional Irish online homeware retailer (synthetic data).")
    min_d, max_d = mkt_all["date"].min().date(), mkt_all["date"].max().date()
    date_range = st.date_input("Period", value=(pd.Timestamp("2025-10-01").date(), max_d),
                               min_value=min_d, max_value=max_d)
    channels = st.multiselect("Channels", sorted(mkt_all["channel"].unique()),
                              default=sorted(mkt_all["channel"].unique()))
    margin = st.slider("Gross margin", 0.20, 0.70, 0.45, 0.05,
                       help="Share of revenue left after product and delivery costs. Used for profit and LTV.")
    st.divider()
    st.caption("Period and channel filters apply to the Overview and Channels tabs. "
               "Models in the other tabs use all channels and the full history.")

if len(date_range) != 2:
    st.info("Pick a start and end date.")
    st.stop()
start, end = (pd.Timestamp(d) for d in date_range)
mkt = mkt_all[mkt_all["channel"].isin(channels)]
period = mkt[(mkt["date"] >= start) & (mkt["date"] <= end)]

fc = get_forecast(mkt_all)
curves = get_curves(mkt_all)
rfm_table, segments, cohorts, ltv = get_customer_tables(orders, customers_df, mkt_all, margin)

tabs = st.tabs(["Overview", "Channels", "Forecast", "Budget optimiser", "Customers", "A/B tests", "SQL", "Method"])

# ---------------------------------------------------------------- overview
with tabs[0]:
    st.header("Executive overview")
    st.caption(f"{start:%d %b %Y} to {end:%d %b %Y}, compared with the previous period of the same length.")
    cmp = kpis.period_comparison(mkt, start, end)
    cards = [("Ad spend", "spend", "€{:,.0f}", "off"), ("Revenue", "revenue", "€{:,.0f}", "normal"),
             ("ROAS", "ROAS", "{:.2f}", "normal"), ("Orders", "conversions", "{:,.0f}", "normal"),
             ("CPA", "CPA", "€{:,.2f}", "inverse"), ("Conversion rate", "CVR", "{:.2f}%", "normal")]
    for col, (label, key, fmt, color) in zip(st.columns(len(cards)), cards):
        cur, prev, chg = cmp[key]
        col.metric(label, fmt.format(cur), None if pd.isna(chg) else f"{chg:+.1f}%", delta_color=color)

    weekly = kpis.summarise(period, freq="W-SUN")
    fig = go.Figure()
    fig.add_bar(x=weekly["date"], y=weekly["revenue"], name="Revenue", marker_color="#93c5fd")
    fig.add_scatter(x=weekly["date"], y=weekly["spend"], name="Ad spend", line=dict(color="#1e3a8a", width=3))
    fig.update_layout(title="Weekly revenue and ad spend", height=360, legend=dict(orientation="h", y=1.1),
                      yaxis_tickprefix="€", margin=dict(t=60, b=20))
    st.plotly_chart(fig, use_container_width=True)

    by_ch = kpis.summarise(period, by=["channel"]).sort_values("ROAS")
    c1, c2 = st.columns(2)
    f1 = px.bar(by_ch, x="ROAS", y="channel", orientation="h", color="channel", color_discrete_map=CHANNEL_COLORS,
                title="Return on ad spend by channel", text_auto=".2f")
    f1.add_vline(x=1 / margin, line_dash="dash", annotation_text=f"Break-even ROAS ({1 / margin:.1f})")
    f1.update_layout(showlegend=False, height=340, margin=dict(t=60, b=20))
    c1.plotly_chart(f1, use_container_width=True)
    f2 = px.pie(by_ch, values="spend", names="channel", hole=0.55, color="channel",
                color_discrete_map=CHANNEL_COLORS, title="Share of spend")
    f2.update_layout(height=340, margin=dict(t=60, b=20))
    c2.plotly_chart(f2, use_container_width=True)

    st.subheader("Key findings")
    st.caption("Generated from the analysis in the other tabs (full history, all channels).")
    tests = {e: abtest.analyse_experiment(ab, e) for e in ab["experiment"].unique()}
    budget_table = budget.optimise_budget(curves)
    for headline, detail in insights.generate(mkt_all, budget_table, ltv, segments, tests, fc):
        with st.expander(headline):
            st.write(detail)

# ---------------------------------------------------------------- channels
with tabs[1]:
    st.header("Channel and campaign performance")
    camp = kpis.summarise(period, by=["channel", "campaign"]).sort_values("revenue", ascending=False)
    st.dataframe(
        camp[["channel", "campaign", "spend", "revenue", "conversions", "CTR", "CPC", "CVR", "CPA", "ROAS", "AOV"]],
        hide_index=True, use_container_width=True,
        column_config={
            "spend": st.column_config.NumberColumn("Spend", format=EUR),
            "revenue": st.column_config.NumberColumn("Revenue", format=EUR),
            "conversions": st.column_config.NumberColumn("Orders", format="%,d"),
            "CTR": st.column_config.NumberColumn(format="%.2f%%"),
            "CPC": st.column_config.NumberColumn(format="€%.2f"),
            "CVR": st.column_config.NumberColumn(format="%.2f%%"),
            "CPA": st.column_config.NumberColumn(format="€%.2f"),
            "ROAS": st.column_config.ProgressColumn(format="%.2f", min_value=0, max_value=float(camp["ROAS"].max())),
            "AOV": st.column_config.NumberColumn(format="€%.2f"),
        })
    with st.expander("KPI definitions"):
        for name, (*_, desc) in kpis.RATIOS.items():
            st.markdown(f"- **{name}**: {desc}")

    metric = st.selectbox("Trend metric", ["ROAS", "CPA", "CVR", "CPC", "CTR", "spend", "revenue"])
    monthly = kpis.summarise(mkt, by=["channel"], freq="MS")
    f = px.line(monthly, x="date", y=metric, color="channel", color_discrete_map=CHANNEL_COLORS, markers=True,
                title=f"Monthly {metric} by channel (full history)")
    f.update_layout(height=380, margin=dict(t=60, b=20))
    st.plotly_chart(f, use_container_width=True)

    ch = st.selectbox("Funnel for channel", sorted(period["channel"].unique()))
    t = kpis.totals(period[period["channel"] == ch])
    funnel = go.Figure(go.Funnel(y=["Impressions", "Clicks", "Orders"],
                                 x=[t["impressions"], t["clicks"], t["conversions"]], textinfo="value+percent previous"))
    funnel.update_layout(height=300, margin=dict(t=20, b=20))
    st.plotly_chart(funnel, use_container_width=True)

# ---------------------------------------------------------------- forecast
with tabs[2]:
    st.header("Revenue forecast")
    c = st.columns(3)
    c[0].metric("Next 13 weeks (forecast)", f"€{fc.forecast['forecast'].sum():,.0f}")
    c[1].metric("Back-test error (MAPE)", f"{fc.mape:.1f}%", help="Average % error on the last 13 weeks, "
                "predicted by a model that had not seen them.")
    c[2].metric("Underlying growth trend", f"{fc.annual_growth:+.1f}% / year")

    f = go.Figure()
    f.add_scatter(x=fc.forecast["week"], y=fc.forecast["upper"], line=dict(width=0), showlegend=False, hoverinfo="skip")
    f.add_scatter(x=fc.forecast["week"], y=fc.forecast["lower"], fill="tonexty", line=dict(width=0),
                  fillcolor="rgba(37,99,235,0.18)", name="80% range")
    f.add_scatter(x=fc.history["week"], y=fc.history["actual"], name="Actual", line=dict(color="#111827"))
    f.add_scatter(x=fc.history["week"], y=fc.history["fitted"], name="Model fit", line=dict(color="#9ca3af", dash="dot"))
    f.add_scatter(x=fc.backtest["week"], y=fc.backtest["predicted"], name="Back-test prediction",
                  line=dict(color="#f59e0b", width=2))
    f.add_scatter(x=fc.forecast["week"], y=fc.forecast["forecast"], name="Forecast", line=dict(color="#2563eb", width=3))
    f.update_layout(height=430, yaxis_tickprefix="€", legend=dict(orientation="h", y=1.08), margin=dict(t=40, b=20))
    st.plotly_chart(f, use_container_width=True)
    st.markdown(
        "**How it works:** weekly revenue is modelled on the log scale as *trend + yearly seasonality "
        "(Fourier terms) + Black Friday week + Christmas week*, fitted by least squares. To check accuracy "
        "honestly, the model was first trained without the last 13 weeks and asked to predict them (orange line). "
        "**Assumption:** spend continues at a similar level; a big budget change would need the optimiser's "
        "response curves instead.")
    st.dataframe(fc.forecast, hide_index=True, use_container_width=True, column_config={
        "week": st.column_config.DateColumn("Week ending"),
        "forecast": st.column_config.NumberColumn(format=EUR), "lower": st.column_config.NumberColumn(format=EUR),
        "upper": st.column_config.NumberColumn(format=EUR)})

# ---------------------------------------------------------------- budget
with tabs[3]:
    st.header("Budget optimiser")
    st.write("Where should the next euro go? Each campaign's response curve shows how revenue grows with spend. "
             "The optimiser moves budget from campaigns where the next euro earns little to those where it earns more.")
    c1, c2 = st.columns(2)
    change = c1.slider("Change total weekly budget by (%)", -30, 30, 0, 5)
    shift = c2.slider("Maximum change for any one campaign (%)", 10, 60, 30, 5,
                      help="Guardrail. Response curves are only reliable near spend levels we have seen.")
    plan = budget.optimise_budget(curves, change, shift)

    cur_spend, new_spend = plan["current_spend"].sum(), plan["recommended_spend"].sum()
    cur_rev, new_rev = plan["current_revenue"].sum(), plan["expected_revenue"].sum()
    cur_profit, new_profit = cur_rev * margin - cur_spend, new_rev * margin - new_spend
    m = st.columns(4)
    m[0].metric("Weekly budget", f"€{new_spend:,.0f}", f"{new_spend - cur_spend:+,.0f}", delta_color="off")
    m[1].metric("Expected weekly revenue", f"€{new_rev:,.0f}", f"{(new_rev / cur_rev - 1) * 100:+.1f}%")
    m[2].metric("Expected weekly profit after ads", f"€{new_profit:,.0f}", f"{new_profit - cur_profit:+,.0f}")
    m[3].metric("Blended ROAS", f"{new_rev / new_spend:.2f}", f"{new_rev / new_spend - cur_rev / cur_spend:+.2f}")

    long = plan.melt(id_vars="campaign", value_vars=["current_spend", "recommended_spend"], var_name="plan",
                     value_name="weekly spend").replace({"current_spend": "Current", "recommended_spend": "Recommended"})
    f = px.bar(long, x="weekly spend", y="campaign", color="plan", barmode="group", orientation="h",
               color_discrete_map={"Current": "#cbd5e1", "Recommended": "#2563eb"}, title="Weekly spend by campaign")
    f.update_layout(height=420, xaxis_tickprefix="€", margin=dict(t=60, b=20), yaxis_title=None)
    st.plotly_chart(f, use_container_width=True)

    st.dataframe(plan, hide_index=True, use_container_width=True, column_config={
        "elasticity": st.column_config.NumberColumn(format="%.2f", help="% revenue change for a 1% spend change"),
        "current_spend": st.column_config.NumberColumn("Current €/wk", format=EUR),
        "recommended_spend": st.column_config.NumberColumn("Recommended €/wk", format=EUR),
        "change_pct": st.column_config.NumberColumn("Change", format="%+.0f%%"),
        "current_revenue": st.column_config.NumberColumn("Revenue now", format=EUR),
        "expected_revenue": st.column_config.NumberColumn("Revenue after", format=EUR),
        "current_roas": st.column_config.NumberColumn("ROAS now", format="%.2f"),
        "marginal_roas_now": st.column_config.NumberColumn("Next-€ return now", format="%.2f"),
        "marginal_roas_after": st.column_config.NumberColumn("Next-€ return after", format="%.2f")})
    st.caption("**Next-€ return** (marginal ROAS) is the revenue from one more euro. A campaign can have a high average "
               "ROAS but a low marginal ROAS when it is close to saturation, e.g. brand search. Budget should flow "
               f"to the highest marginal return, and stop where it falls below break-even (1 / margin = {1 / margin:.2f}).")

    pick = st.multiselect("Response curves", [c.campaign for c in curves],
                          default=[plan.iloc[0]["campaign"], plan.iloc[-1]["campaign"]])
    pts = pd.concat([budget.curve_points(c) for c in curves if c.campaign in pick]) if pick else pd.DataFrame()
    if len(pts):
        f = px.line(pts, x="spend", y="revenue", color="campaign", title="Weekly revenue vs weekly spend (model)")
        marks = plan[plan["campaign"].isin(pick)]
        f.add_scatter(x=marks["current_spend"], y=marks["current_revenue"], mode="markers", name="Current",
                      marker=dict(size=11, color="#64748b"))
        f.add_scatter(x=marks["recommended_spend"], y=marks["expected_revenue"], mode="markers", name="Recommended",
                      marker=dict(size=11, color="#2563eb", symbol="diamond"))
        f.update_layout(height=380, xaxis_tickprefix="€", yaxis_tickprefix="€", margin=dict(t=60, b=20))
        st.plotly_chart(f, use_container_width=True)
    with st.expander("Model diagnostics"):
        st.dataframe(pd.DataFrame([{"campaign": c.campaign, "elasticity": c.elasticity, "std. error": c.elasticity_se,
                                    "R²": c.r_squared} for c in curves]).round(3), hide_index=True)
        st.caption("Each curve is a regression of log(weekly revenue) on log(weekly spend), with trend, seasonality and "
                   "peak-week controls. It shows correlation, not proof of cause: a geo or holdout experiment is the "
                   "gold standard before moving large budgets.")

# ---------------------------------------------------------------- customers
with tabs[4]:
    st.header("Customers")
    st.subheader("RFM segments")
    st.caption("Recency, Frequency and Monetary value, scored at the end of the data. Each segment has a suggested action.")
    f = px.bar(segments, x="segment", y=["share_of_customers_%", "share_of_revenue_%"], barmode="group",
               labels={"value": "%", "variable": ""}, color_discrete_sequence=["#cbd5e1", "#2563eb"])
    f.update_layout(height=340, margin=dict(t=20, b=20))
    f.for_each_trace(lambda t: t.update(name="Share of customers" if "customers" in t.name else "Share of revenue"))
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(segments, hide_index=True, use_container_width=True, column_config={
        "avg_recency_days": st.column_config.NumberColumn("Avg days since order", format="%.0f"),
        "avg_orders": st.column_config.NumberColumn("Avg orders", format="%.2f"),
        "avg_value": st.column_config.NumberColumn("Avg lifetime €", format="€%.0f"),
        "total_value": st.column_config.NumberColumn("Total €", format=EUR),
        "share_of_customers_%": st.column_config.NumberColumn("% customers", format="%.1f"),
        "share_of_revenue_%": st.column_config.NumberColumn("% revenue", format="%.1f")})

    st.subheader("LTV vs acquisition cost by channel")
    f = px.bar(ltv, x="channel", y=["CAC", "LTV_180d"], barmode="group",
               color_discrete_sequence=["#f97316", "#16a34a"], labels={"value": "€ per new customer", "variable": ""})
    f.update_layout(height=340, margin=dict(t=20, b=20))
    st.plotly_chart(f, use_container_width=True)
    st.caption("LTV = gross profit from a customer's first 180 days. CAC = channel spend / new customers acquired. "
               "Email and brand search mostly reach existing customers, so their CAC is low and their LTV:CAC flattering.")
    st.dataframe(ltv[["channel", "new_customers", "CAC", "LTV_180d", "orders_per_customer", "LTV_to_CAC"]].round(2),
                 hide_index=True, use_container_width=True)

    st.subheader("Cohort retention")
    heat = cohorts.drop(columns="cohort_size").drop(columns=0)
    f = px.imshow(heat, text_auto=".1f", aspect="auto", color_continuous_scale="Blues",
                  labels=dict(x="Months since first order", y="First-order month", color="% active"))
    f.update_layout(height=620, margin=dict(t=20, b=20))
    st.plotly_chart(f, use_container_width=True)
    st.caption("Each cell: % of customers from that month's cohort who ordered again N months later.")

# ---------------------------------------------------------------- A/B tests
with tabs[5]:
    st.header("A/B test analysis")
    exp = st.selectbox("Experiment", ab["experiment"].unique())
    desc = ab.loc[ab["experiment"] == exp, "description"].iloc[0]
    st.caption(desc)
    r = abtest.analyse_experiment(ab, exp)
    c = st.columns(4)
    c[0].metric("Control conversion", f"{r.control_rate * 100:.2f}%", f"{r.control_sessions:,} sessions", delta_color="off")
    c[1].metric("Variant conversion", f"{r.variant_rate * 100:.2f}%", f"{r.relative_lift:+.1f}% lift")
    c[2].metric("p-value", f"{r.p_value:.4f}", "significant" if r.significant else "not significant",
                delta_color="normal" if r.significant else "off")
    c[3].metric("95% CI for lift", f"{r.lift_ci_low:+.1f}% to {r.lift_ci_high:+.1f}%")
    (st.success if r.significant and r.relative_lift > 0 else st.info)(r.verdict)

    cum = abtest.cumulative_lift(ab, exp)
    f = go.Figure()
    f.add_scatter(x=cum["date"], y=cum["relative_lift"], name="Cumulative lift %", line=dict(color="#2563eb", width=3))
    f.add_scatter(x=cum["date"], y=cum["p_value"], name="p-value", yaxis="y2", line=dict(color="#f97316", dash="dot"))
    f.add_hline(y=0, line_color="#9ca3af")
    f.update_layout(height=340, title="How the result evolved day by day",
                    yaxis=dict(title="Lift %"), yaxis2=dict(title="p-value", overlaying="y", side="right", range=[0, 1]),
                    legend=dict(orientation="h", y=1.12), margin=dict(t=70, b=20))
    st.plotly_chart(f, use_container_width=True)
    st.caption("Early on the lift swings widely. Deciding the run length in advance, and not stopping as soon as "
               "p dips below 0.05, avoids false wins.")

    st.subheader("Plan the next test")
    c1, c2 = st.columns(2)
    base = c1.number_input("Baseline conversion rate (%)", 0.1, 50.0, 2.8, 0.1) / 100
    mde = c2.number_input("Smallest lift worth detecting (%)", 1.0, 50.0, 5.0, 0.5) / 100
    n = abtest.sample_size(base, mde)
    daily = ab.groupby(["date", "group"])["sessions"].sum().mean()
    st.write(f"You need about **{n:,} sessions per group** (95% confidence, 80% power), roughly "
             f"**{n / daily:.0f} days** at current traffic.")

# ---------------------------------------------------------------- SQL
with tabs[6]:
    st.header("SQL explorer")
    st.caption("The same data loaded into an in-memory SQLite database. Tables: marketing_daily, orders, customers, ab_tests.")
    con = get_sql(data)
    queries = sql.saved_queries()
    title = st.selectbox("Saved query", list(queries))
    q = st.text_area("Query", queries[title], height=260)
    if st.button("Run query", type="primary"):
        if not q.lstrip().lower().startswith(("select", "with")):
            st.error("Only SELECT queries are allowed here.")
        else:
            try:
                st.dataframe(sql.run(con, q), hide_index=True, use_container_width=True)
            except Exception as exc:  # show SQL errors to the user instead of crashing the app
                st.error(str(exc))

# ---------------------------------------------------------------- method
with tabs[7]:
    st.header("Method, assumptions and limits")
    st.markdown("""
**Business question.** Hearth & Oak spends about €650k a year on eight campaigns across six advertising channels. Management wants to know:
1. Which channels and campaigns are really paying back?
2. Where should next quarter's budget go?
3. What revenue should we plan for?
4. Which customers should we keep, win back, or stop paying to retarget?
5. Did our website experiments actually work?

**Data.** Synthetic, generated by `scripts/generate_data.py` with a fixed random seed. Real ad-account data is
confidential, and synthetic data with *known, planted effects* lets us check that each method finds the truth:
diminishing returns per campaign, rising generic-search costs in 2025, an over-funded display campaign,
a TikTok campaign that improves after launch, Black Friday and Christmas peaks, and one real and one null A/B test.

**Methods.**
- *KPIs*: rates computed from summed totals, never averaged daily ratios.
- *Forecast*: log-linear regression with trend, Fourier seasonality and peak-week dummies; honest 13-week back-test.
- *Budget*: per-campaign log-log response curves (a simple marketing mix model) and constrained optimisation (SLSQP).
- *Customers*: RFM segmentation with actions, monthly cohort retention, 180-day LTV vs CAC by channel.
- *Experiments*: two-proportion z-test, confidence interval for the lift, power-based sample-size planning.

**Limits.** Attribution is last-click, so upper-funnel channels (display, social) may be under-credited.
Response curves show correlation, not proof of cause. Forecasts assume a similar spend pattern.
Each limit is a next step: incrementality tests, multi-touch attribution, and a Bayesian MMM.
""")
