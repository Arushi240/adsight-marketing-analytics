# AdSight: marketing analytics and budget decision support

**Business question:** a mid-sized online retailer spends about €650k a year on advertising across six channels.
Which channels actually pay back, where should next quarter's budget go, what revenue should we plan for,
and which customers should we keep, win back or stop paying to reach?

AdSight is an interactive dashboard that answers those questions for **Hearth & Oak**, a fictional Irish online
homeware retailer. It combines KPI reporting, forecasting, a marketing-mix budget optimiser, customer
segmentation and A/B-test analysis, and turns the results into plain-English recommendations.

> The findings are written up for a manager in [REPORT.md](REPORT.md).

---

## Key findings (from the 2024 to 2025 data)

| # | Finding | Recommended action | Estimated impact |
|---|---------|--------------------|------------------|
| 1 | Programmatic display returns only **€0.73 for the next €1** spent (break-even is €2.22 at a 45% margin), and its new customers are worth 0.6× what they cost to acquire. | Cut display by 30% and move the money to Shopping, Brand Search, Email and Retargeting. | **+5.6% revenue at the same budget**, about €140k a year; about €63k a year more profit after ad costs. |
| 2 | Generic search cost per order rose 8% in 2025 while every other campaign got cheaper. | Review keyword match types and bids before adding budget. | Protects the largest single line of spend. |
| 3 | 6,348 "at-risk" customers (15% of customers) hold 23% of lifetime revenue. | Run a win-back email programme before buying new customers. | Retains revenue at email cost (CPA about €6, against €13 to €58 on paid media). |
| 4 | The one-page checkout test lifted conversion by **9.0%** (p < 0.001). The hero-video test was inconclusive: too small to detect such a small effect. | Ship the one-page checkout. Don't test small cosmetic changes at current traffic. | About +9% orders from site traffic. |
| 5 | Revenue for the next 13 weeks (Q1 2026) is forecast at about **€588k**; the model was 92.8% accurate on held-out data. | Use this as the Q1 planning baseline. | Sets realistic targets. |

## What's in the dashboard

| Tab | What it shows | Business-analysis skill |
|-----|---------------|-------------------------|
| **Overview** | KPI cards against the previous period, weekly trend, ROAS by channel with a break-even line, automatically generated findings | KPI design, executive reporting |
| **Channels** | Campaign league table (CTR, CPC, CVR, CPA, ROAS, AOV), monthly trends, funnel | Performance analysis |
| **Forecast** | 13-week revenue forecast with an 80% range and an honest back-test | Time-series forecasting |
| **Budget optimiser** | Response curves per campaign, recommended reallocation with what-if sliders for budget and guardrails | Marketing mix modelling, optimisation, scenario planning |
| **Customers** | RFM segments with actions, LTV vs CAC by channel, cohort retention heatmap | Customer analytics |
| **A/B tests** | Significance test, confidence interval, day-by-day lift, sample-size planner | Experimental design, statistics |
| **SQL** | Saved analytical queries (CTEs, joins, conditional aggregation) on a SQLite copy of the data | SQL |
| **Method** | Assumptions, methods and limits | Critical evaluation |

## How to run it

Requires Python 3.10 or later.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python scripts/generate_data.py    # optional: the app generates the data if it is missing
streamlit run app.py
pytest                             # 10 tests
```

## Project structure

```
app.py                  Streamlit dashboard
adsight/
  data.py               loads (and if needed generates) the data
  kpis.py               KPI definitions; ratios always computed from summed totals
  forecast.py           log-linear regression forecast with Fourier seasonality and back-test
  budget.py             per-campaign response curves and the SLSQP budget optimiser
  customers.py          RFM segmentation, cohort retention, LTV vs CAC
  abtest.py             two-proportion z-test, confidence intervals, sample-size planning
  insights.py           turns results into plain-English findings
  sql.py                in-memory SQLite and the saved queries
sql/                    the analytical SQL queries
scripts/generate_data.py  synthetic data generator (fixed seed, fully documented)
tests/                  unit tests and model-validation tests
REPORT.md               business report for a non-technical manager
```

## Data, and why it is synthetic

Real ad-account data is confidential, so the generator builds a realistic two-year dataset: 5,604 campaign-days,
61,453 orders and 41,311 customers. It uses real-world mechanics:
diminishing returns to spend, weekly and yearly seasonality, Black Friday and Christmas peaks, rising search
competition, a newly launched TikTok campaign that improves as it learns, and repeat buying driven by loyalty and recency.

Because the "true" effects are known, we can **check that each method recovers them**. That is not possible with real data.

| Planted in the data | What the analysis found |
|---------------------|-------------------------|
| Spend elasticity: Brand 0.35, Generic 0.70, Shopping 0.75, Prospecting 0.80, Display 0.50, Email 0.30 | 0.36, 0.71, 0.77, 0.86, 0.53, 0.33 |
| Retargeting elasticity 0.40 | 0.54 (overstated: see limits) |
| TikTok elasticity 0.85, improving over time | 0.67 (understated: the ramp-up is confounded with spend) |
| Underlying demand growth of 12% a year | 11.8% a year |
| Checkout test: true lift +9% | Measured +9.0%, significant |
| Hero-video test: true lift +1% | Measured −3.3%, not significant, and flagged as underpowered |

## Limits and next steps

- **Attribution is last-click**, so display and social (upper funnel) are likely under-credited. Next step: geo-holdout or conversion-lift tests to measure true incrementality before cutting display.
- **Response curves show correlation, not proof of cause.** Estimates are less reliable for campaigns that are changing quickly (TikTok). A Bayesian MMM with adstock (carry-over) effects would be the next model.
- **The optimiser is limited to ±30% per campaign**, because the curves are only trustworthy near observed spend.
- **The forecast assumes spend continues as before.** A large budget change should be planned with the response curves instead.

## Tools

Python, pandas, NumPy, statsmodels (OLS), SciPy (optimisation, statistics), Plotly, Streamlit, SQLite, pytest.
