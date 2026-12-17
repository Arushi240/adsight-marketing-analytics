<div align="center">

# 📊 AdSight

### Marketing analytics and budget decision support

*Where should the next euro of advertising go?*

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-data-150458?logo=pandas&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-10%20passing-2ea44f)

</div>

**Hearth & Oak**, a fictional Irish online homeware retailer, spends about **€650k a year** on eight
advertising campaigns across six channels. AdSight answers five questions management actually asks:

1. Which channels and campaigns really pay back?
2. Where should next quarter's budget go?
3. What revenue should we plan for?
4. Which customers should we keep, win back, or stop paying to reach?
5. Did our website experiments work?

It combines KPI reporting, forecasting, a marketing-mix budget optimiser, customer segmentation and A/B-test
analysis in one interactive dashboard, and turns the results into plain-English recommendations.

> 📄 **The findings are written up as a business memo for a manager in [REPORT.md](REPORT.md).**

<p align="center">
  <img src="docs/images/dashboard_overview.jpg" alt="AdSight dashboard: executive overview with KPI cards and weekly revenue chart" width="900">
</p>

---

## 🎯 Results at a glance

<table>
<tr>
<td align="center" width="25%"><h2>+5.6%</h2>revenue from moving budget,<br>at the <b>same</b> total spend<br><sub>≈ €140k a year</sub></td>
<td align="center" width="25%"><h2>€0.73</h2>returned by the next €1<br>spent on display ads<br><sub>break-even is €2.22</sub></td>
<td align="center" width="25%"><h2>+9.0%</h2>conversion lift from the<br>one-page checkout<br><sub>p &lt; 0.001</sub></td>
<td align="center" width="25%"><h2>7.2%</h2>forecast error on weeks<br>the model never saw<br><sub>13-week back-test</sub></td>
</tr>
</table>

| # | Finding | Recommended action |
|---|---------|--------------------|
| 1 | Display returns €0.73 per extra €1, and its new customers are worth only 0.64× what they cost to acquire. | Cut display 30%; move the money to Shopping, Brand Search, Email and Retargeting. |
| 2 | Generic search is the only campaign whose cost per order *rose* in 2025 (+8%). | Review keywords and bids before adding budget. |
| 3 | 6,348 at-risk customers (15% of customers) hold 23% of lifetime revenue. | Win-back emails at about €6 per order, against €13 to €58 on paid media. |
| 4 | The one-page checkout lifted conversion 9%; the hero-video test was too small to tell. | Ship the checkout. Test bolder changes. |
| 5 | Q1 2026 revenue is forecast at about €588k. | Use this as the planning baseline. |

---

## 💶 1. Where should the budget go?

Every campaign has **diminishing returns**: the more you spend, the less each extra euro brings back.
AdSight estimates a response curve for each campaign from two years of weekly data.

<p align="center"><img src="docs/images/response_curves.png" alt="Revenue response curves for Shopping, Generic search and Display" width="820"></p>

What matters for budgeting is not the *average* return but the return on the **next** euro (marginal ROAS).
Brand search has a high average ROAS but is close to saturation; display is below break-even.

<p align="center"><img src="docs/images/marginal_return.png" alt="Revenue from the next euro of spend, by campaign, against a €2.22 break-even line" width="820"></p>

The optimiser moves money from low to high marginal return, keeping total spend fixed and capping any single
change at ±30% (the curves are only trustworthy near spend levels we have actually seen).

<p align="center"><img src="docs/images/budget_reallocation.png" alt="Recommended percentage change in weekly spend for each campaign" width="820"></p>

In the dashboard, sliders let a manager test scenarios: *what if the budget is cut 10%? What if we allow bigger shifts?*

<p align="center"><img src="docs/images/dashboard_budget.jpg" alt="Budget optimiser tab in the dashboard, with sliders and current versus recommended spend" width="900"></p>

---

## 📈 2. What revenue should we plan for?

A transparent regression model (trend + yearly seasonality + Black Friday and Christmas weeks) forecasts the
next 13 weeks. To test it honestly, it was first trained **without** the last 13 weeks and asked to predict them:
it was off by 7.2% on average.

<p align="center"><img src="docs/images/forecast.png" alt="Weekly revenue for 2024 and 2025 with a 13-week forecast and 80% range" width="820"></p>

---

## 👥 3. Which customers matter?

**RFM segmentation** (Recency, Frequency, Monetary value) groups customers by behaviour, and gives each
segment a concrete action.

<p align="center"><img src="docs/images/segments.png" alt="Share of customers and share of revenue for each RFM segment" width="820"></p>

**Lifetime value vs acquisition cost** shows whether the customers each channel brings in are worth what they cost.

<p align="center"><img src="docs/images/ltv_cac.png" alt="LTV to CAC ratio by channel with a pay-back line at 1" width="820"></p>

<details>
<summary><b>Cohort retention heatmap</b> (click to expand)</summary>
<br>
<p align="center"><img src="docs/images/cohort_retention.png" alt="Monthly cohort retention heatmap" width="820"></p>
</details>

---

## 🧪 4. Did the experiments work?

Two website A/B tests were analysed with a two-proportion z-test and confidence intervals. The chart shows why
a test's length must be fixed in advance: after two days, the checkout test looked like a +18% winner.

<p align="center"><img src="docs/images/ab_tests.png" alt="Cumulative conversion lift by day for two A/B tests" width="820"></p>

The dashboard also includes a **sample-size planner**: enter the baseline conversion rate and the smallest lift
worth detecting, and it tells you how many sessions, and days, the test needs.

---

## 🧭 What's in the dashboard

| Tab | What it shows | Skill demonstrated |
|-----|---------------|--------------------|
| **Overview** | KPI cards against the previous period, weekly trend, ROAS by channel, automatic key findings | KPI design, executive reporting |
| **Channels** | Campaign league table (CTR, CPC, CVR, CPA, ROAS, AOV), monthly trends, funnel | Performance analysis |
| **Forecast** | 13-week forecast with 80% range and back-test | Time-series forecasting |
| **Budget optimiser** | Response curves, recommended reallocation, what-if sliders | Marketing mix modelling, optimisation |
| **Customers** | RFM segments with actions, LTV vs CAC, cohort retention | Customer analytics |
| **A/B tests** | Significance test, confidence interval, day-by-day lift, sample-size planner | Experimental design, statistics |
| **SQL** | Saved analytical queries (CTEs, joins, conditional aggregation) | SQL |
| **Method** | Assumptions, methods and limits | Critical evaluation |

---

## 🔬 Can the results be trusted?

The data is **synthetic** because real ad-account data is confidential. That turns out to be useful:
because the "true" effects were built into the data, we can check whether each method finds them,
which is impossible with real data.

| Built into the data | What the analysis found | |
|---------------------|-------------------------|---|
| Spend elasticity: Brand 0.35 · Generic 0.70 · Shopping 0.75 · Prospecting 0.80 · Display 0.50 · Email 0.30 | 0.36 · 0.71 · 0.77 · 0.86 · 0.53 · 0.33 | ✅ |
| Retargeting elasticity 0.40 | 0.54 | ⚠️ overstated |
| TikTok elasticity 0.85, improving after launch | 0.67 | ⚠️ ramp-up confuses the model |
| Underlying growth of 12% a year | 11.8% a year | ✅ |
| Checkout test: true lift +9% | +9.0%, significant | ✅ |
| Hero-video test: true lift +1% | −3.3%, not significant, flagged as underpowered | ✅ correct call |

Where the model is weak (TikTok), the report recommends **holding** budget and running a holdout test
instead of acting on the number.

<details>
<summary><b>Dataset details</b></summary>

`scripts/generate_data.py` (fixed seed) creates two years of data: 5,604 campaign-days, 61,453 orders and
41,311 customers. It includes diminishing returns to spend, weekly and yearly seasonality, Black Friday and
Christmas peaks, rising generic-search costs in 2025, a TikTok campaign that improves after launch, repeat
buying driven by loyalty and recency, and two A/B tests (one real effect, one near-null).
</details>

<details>
<summary><b>Limits and next steps</b></summary>

- **Last-click attribution** under-credits upper-funnel channels such as display and social. Next step: geo-holdout tests to measure true incrementality before cutting display.
- **Response curves show correlation, not proof of cause.** Next step: a Bayesian marketing mix model with adstock (carry-over) effects.
- **The optimiser is capped at ±30% per campaign**, because the curves are only reliable near observed spend.
- **The forecast assumes spend continues as before.** Large budget changes should be planned with the response curves.
</details>

---

## 🚀 Run it yourself

Requires Python 3.10 or later.

```bash
git clone https://github.com/Arushi240/adsight-marketing-analytics.git
cd adsight-marketing-analytics
python -m venv .venv
.venv\Scripts\activate                 # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py                    # opens the dashboard in your browser
```

Other commands:

```bash
pytest                                  # 10 tests: KPI maths, statistics, and model validation
python scripts/generate_data.py         # rebuild the dataset
python scripts/make_readme_charts.py    # redraw the charts in this README
```

<details>
<summary><b>Project structure</b></summary>

```
app.py                      Streamlit dashboard
adsight/
  data.py                   loads (and if needed generates) the data
  kpis.py                   KPI definitions; ratios always computed from summed totals
  forecast.py               log-linear regression forecast with Fourier seasonality and back-test
  budget.py                 per-campaign response curves and the SLSQP budget optimiser
  customers.py              RFM segmentation, cohort retention, LTV vs CAC
  abtest.py                 two-proportion z-test, confidence intervals, sample-size planning
  insights.py               turns results into plain-English findings
  sql.py                    in-memory SQLite and the saved queries
sql/                        analytical SQL queries
scripts/
  generate_data.py          synthetic data generator (fixed seed, documented)
  make_readme_charts.py     draws the charts in docs/images
tests/                      unit tests and model-validation tests
docs/images/                README charts and screenshots
REPORT.md                   business report for a non-technical manager
```
</details>

## 🛠️ Tools

**Python** · pandas · NumPy · statsmodels (OLS) · SciPy (optimisation, statistics) · Plotly · Streamlit ·
Matplotlib · SQLite · pytest
