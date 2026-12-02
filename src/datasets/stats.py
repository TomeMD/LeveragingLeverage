"""Statistics and features of a price dataset (Dataset Info page). Pure functions without Streamlit: they take the
loaded DataFrame (Date and Adj Close, sorted by date) and return new values or DataFrames, without modifying it."""
import numpy as np
import pandas as pd

from src.backtest.strategy.Strategy import Strategy

PRICE = "Adj Close"
MA_WINDOW = 200  # Rows (trading days): the MA200 of the risk control


def periods_per_year(df, date_col="Date"):
    # Rows per year of the dataset (about 252 with daily data, 12 with monthly data), used to annualise
    days = (df[date_col].iloc[-1] - df[date_col].iloc[0]).days
    return (len(df) - 1) * 365.25 / days if days > 0 else float("nan")


def periodicity(df, date_col="Date"):
    # Usual spacing between rows, from the median number of calendar days between consecutive dates
    step = df[date_col].diff().dt.days.median()
    if pd.isna(step):
        return "Unknown"
    if step <= 4:
        return "Daily"
    if step <= 10:
        return "Weekly"
    if 25 <= step <= 35:
        return "Monthly"
    return f"Every {step:g} days"


def summary(df, date_col="Date"):
    """Shape of the dataset: rows, dates, periodicity, gaps, since when High/Low are real and whether the prices
    include dividends. Values that cannot be computed are None."""
    dates = df[date_col]
    out = {"rows": len(df), "first": dates.iloc[0], "last": dates.iloc[-1], "periodicity": periodicity(df, date_col),
           "missing_weekdays": None, "longest_gap": None, "real_high_low_since": None, "dividends": None}

    if len(df) > 1:
        gaps = dates.diff().dt.days.to_numpy()
        i = int(np.nanargmax(gaps))
        out["longest_gap"] = (int(gaps[i]), dates.iloc[i - 1], dates.iloc[i])

    # Weekdays between the first and the last date without a row (holidays included); only meaningful with daily data
    if out["periodicity"] == "Daily":
        weekdays = pd.bdate_range(out["first"], out["last"])
        out["missing_weekdays"] = len(weekdays.difference(pd.DatetimeIndex(dates).normalize()))

    # Old index data repeats the close as High and Low (e.g. the S&P 500 before 1962): real ranges start later
    if {"High", "Low"} <= set(df.columns):
        real = (df["High"] != df["Low"]).to_numpy()
        out["real_high_low_since"] = dates[real].iloc[0] if real.any() else False

    # A price index has Adj Close = Close: the prices do not include the dividends
    if "Close" in df.columns:
        same = np.isclose(df[PRICE].to_numpy(float), df["Close"].to_numpy(float), rtol=1e-9, equal_nan=True)
        out["dividends"] = "Not included" if same.all() else "Adjusted"
    return out


def _underwater_runs(dd):
    # First and last row of each run of consecutive rows below the previous maximum (drawdown < 0)
    under = dd < 0
    starts = np.flatnonzero(under & ~np.r_[False, under[:-1]])
    ends = np.flatnonzero(under & ~np.r_[under[1:], False])
    return starts, ends


def returns(df, date_col="Date"):
    # Simple return of each row against the previous one (the first row has none)
    out = pd.DataFrame({date_col: df[date_col], "Return": df[PRICE].pct_change()})
    return out.iloc[1:].reset_index(drop=True)


def return_stats(df, date_col="Date"):
    """Returns and risk of the index: annualised return, volatility, drawdowns and best and worst rows."""
    price = df[PRICE].to_numpy(float)
    dates = df[date_col].reset_index(drop=True)
    days = (dates.iloc[-1] - dates.iloc[0]).days
    rets = returns(df, date_col)
    _, ath, dd, _ = Strategy.compute_drawdowns(df)

    trough = int(np.argmin(dd))
    peak = int(np.flatnonzero(price[:trough + 1] == ath[trough])[-1])  # Last maximum before the trough
    last_max = int(np.flatnonzero(dd == 0)[-1])
    r = rets["Return"]
    best, worst = (int(r.idxmax()), int(r.idxmin())) if r.notna().any() else (None, None)
    # Longest time below a previous maximum: from the maximum to the first date back at it (or to the last date)
    starts, ends = _underwater_runs(dd)
    longest = None
    if len(starts):
        back = dates.to_numpy()[np.minimum(ends + 1, len(dd) - 1)]
        k = int(np.argmax(back - dates.to_numpy()[starts - 1]))
        longest = ((back[k] - dates[starts[k] - 1]).days, dates[starts[k] - 1], dates[ends[k] + 1] if ends[k] + 1 < len(dd) else pd.NaT)
    return {
        "total_return": price[-1] / price[0] - 1,
        "annual_return": (price[-1] / price[0]) ** (365 / days) - 1 if days > 0 else float("nan"),
        "volatility": r.std() * np.sqrt(periods_per_year(df, date_col)),
        "max_drawdown": dd[trough], "max_drawdown_peak": dates[peak], "max_drawdown_trough": dates[trough],
        "current_drawdown": dd[-1], "last_max": dates[last_max],
        "best": (r[best], rets[date_col][best]) if best is not None else None,
        "worst": (r[worst], rets[date_col][worst]) if worst is not None else None,
        "positive_share": (r > 0).mean() if len(r) else float("nan"),
        "longest_underwater": longest,  # (calendar days, maximum, recovery or NaT) or None if it never fell
    }


def drawdown_episodes(df, top=10, date_col="Date"):
    """The deepest drawdowns of the index: from a maximum (peak) to the lowest price before recovering it (trough), and
    the first date back at that maximum (recovery, NaT if it has not recovered yet). Durations in calendar days."""
    _, _, dd, _ = Strategy.compute_drawdowns(df)
    dates = df[date_col].reset_index(drop=True)
    # Each episode is a run of consecutive rows below the previous maximum
    starts, ends = _underwater_runs(dd)
    if not len(starts):
        return pd.DataFrame(columns=["Peak", "Trough", "Recovery", "Depth", "Decline days", "Recovery days", "Underwater days"])
    depths = np.minimum.reduceat(dd, starts)  # Starts are increasing, each slice covers its episode and the rows after it at 0
    rows = []
    for k in np.argsort(depths, kind="stable")[:top]:
        s, e = starts[k], ends[k]
        t = s + int(np.argmin(dd[s:e + 1]))
        peak, trough = dates[s - 1], dates[t]  # dd[0] is always 0, so every episode starts after a maximum
        recovery = dates[e + 1] if e + 1 < len(dd) else pd.NaT
        rows.append({"Peak": peak, "Trough": trough, "Recovery": recovery, "Depth": dd[t],
                     "Decline days": (trough - peak).days,
                     "Recovery days": (recovery - trough).days if pd.notna(recovery) else np.nan,
                     "Underwater days": ((recovery if pd.notna(recovery) else dates.iloc[-1]) - peak).days})
    return pd.DataFrame(rows)


def features(df, ma_window=MA_WINDOW, vol_window=None, date_col="Date"):
    """Features of each row: return, drawdown from the maximum, moving average (as the risk control computes it) and
    annualised rolling volatility over vol_window rows (by default about one year)."""
    price, _, dd, _ = Strategy.compute_drawdowns(df)
    ppy = periods_per_year(df, date_col)
    if vol_window is None:
        vol_window = max(2, round(ppy)) if np.isfinite(ppy) else 2
    rets = df[PRICE].pct_change()
    return pd.DataFrame({
        date_col: df[date_col].to_numpy(),
        PRICE: price,
        "Return": rets.to_numpy(),
        "Drawdown": dd,
        f"MA{ma_window}": Strategy.compute_moving_average(price, ma_window),
        "Volatility": (rets.rolling(vol_window).std() * np.sqrt(ppy)).to_numpy(),
    })
