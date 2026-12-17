"""Weekly revenue forecast with an explainable regression model.

Model:  log(weekly revenue) = trend + annual seasonality (Fourier terms)
                              + Black Friday week + Christmas week
Fitted with ordinary least squares (statsmodels). Prediction intervals come
from the regression and are converted back from the log scale.

A log-linear regression is used instead of a black-box model so that each
part of the forecast can be explained to a non-technical manager.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

HARMONICS = 3
YEAR_WEEKS = 365.25 / 7


def black_friday(year: int) -> pd.Timestamp:
    """Black Friday is the day after the fourth Thursday of November."""
    nov1 = pd.Timestamp(year, 11, 1)
    first_thu = nov1 + pd.Timedelta(days=(3 - nov1.weekday()) % 7)
    return first_thu + pd.Timedelta(weeks=3, days=1)


def weekly_series(marketing: pd.DataFrame, metric: str = "revenue") -> pd.Series:
    s = marketing.groupby(pd.Grouper(key="date", freq="W-SUN"))[metric].sum()
    # Drop a partial final week so it does not look like a sudden fall.
    last_day = marketing["date"].max()
    if s.index[-1] > last_day:
        s = s.iloc[:-1]
    return s


def design(index: pd.DatetimeIndex, origin: pd.Timestamp) -> pd.DataFrame:
    t = ((index - origin).days / 7).to_numpy(dtype=float)
    week_start = index - pd.Timedelta(days=6)
    X = pd.DataFrame({"const": 1.0, "trend": t}, index=index)
    doy = index.dayofyear.to_numpy() / 365.25 * YEAR_WEEKS
    for k in range(1, HARMONICS + 1):
        X[f"sin{k}"] = np.sin(2 * np.pi * k * doy / YEAR_WEEKS)
        X[f"cos{k}"] = np.cos(2 * np.pi * k * doy / YEAR_WEEKS)
    bf = np.array([black_friday(d.year) for d in index])
    X["black_friday_week"] = ((bf >= week_start) & (bf <= index)).astype(float)
    xmas = pd.to_datetime([f"{d.year}-12-25" for d in index])
    X["christmas_week"] = ((xmas >= week_start) & (xmas <= index)).astype(float)
    return X


@dataclass
class ForecastResult:
    history: pd.DataFrame      # week, actual, fitted
    forecast: pd.DataFrame     # week, forecast, lower, upper
    backtest: pd.DataFrame     # week, actual, predicted (hold-out period)
    mape: float                # mean absolute percentage error on the hold-out
    annual_growth: float       # underlying trend, % per year


def _fit(y: pd.Series, origin: pd.Timestamp):
    return sm.OLS(np.log(y), design(y.index, origin)).fit()


def _predict(model, index, origin, alpha=0.2) -> pd.DataFrame:
    pred = model.get_prediction(design(index, origin)).summary_frame(alpha=alpha)
    # Back-transform from the log scale, with the lognormal mean correction.
    var = model.scale
    return pd.DataFrame({
        "forecast": np.exp(pred["mean"] + var / 2),
        "lower": np.exp(pred["obs_ci_lower"]),
        "upper": np.exp(pred["obs_ci_upper"]),
    }, index=index)


def forecast_revenue(marketing: pd.DataFrame, horizon_weeks: int = 13, holdout_weeks: int = 13) -> ForecastResult:
    y = weekly_series(marketing)
    y = y[y > 0]
    origin = y.index[0]

    # 1) Back-test: fit on everything except the last `holdout_weeks`, predict them, measure error.
    train, test = y.iloc[:-holdout_weeks], y.iloc[-holdout_weeks:]
    bt_model = _fit(train, origin)
    bt_pred = _predict(bt_model, test.index, origin)["forecast"]
    mape = float(np.mean(np.abs(bt_pred - test) / test) * 100)

    # 2) Refit on all data and forecast forward.
    model = _fit(y, origin)
    future = pd.date_range(y.index[-1] + pd.Timedelta(weeks=1), periods=horizon_weeks, freq="W-SUN")
    fc = _predict(model, future, origin)
    fitted = np.exp(model.fittedvalues + model.scale / 2)

    return ForecastResult(
        history=pd.DataFrame({"week": y.index, "actual": y.values, "fitted": fitted.values}),
        forecast=fc.reset_index(names="week"),
        backtest=pd.DataFrame({"week": test.index, "actual": test.values, "predicted": bt_pred.values}),
        mape=mape,
        annual_growth=float((np.exp(model.params["trend"] * YEAR_WEEKS) - 1) * 100),
    )
