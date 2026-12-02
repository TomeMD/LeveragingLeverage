import numpy as np
import pandas as pd
import streamlit as st

from src.datasets import stats
from src.datasets.dates import filter_by_date_range
from src.glossary.terms import tip
from src.utils.utils import _chart_zoom, _show_zoomable_chart
from src.visualization import plot_drawdown, plot_price_ma, plot_volatility, plot_returns_histogram

MA_COL = f"MA{stats.MA_WINDOW}"
CHARTS = ["Drawdown", f"Price and {MA_COL}", "Volatility", "Returns"]
FEATURE_COLS = ["Return", "Drawdown", MA_COL, "Volatility"]
PCT_COLS = ["Return", "Drawdown", "Volatility"]  # Fractions, shown in %
# What a row is, to name the returns (the page also works with weekly or monthly data)
ROW_UNIT = {"Daily": "day", "Weekly": "week", "Monthly": "month"}
RETURNS_LABEL = {"day": "Daily returns", "week": "Weekly returns", "month": "Monthly returns"}


def _date(d):
    return f"{pd.Timestamp(d):%Y-%m-%d}"


def _pct(x, sign=False):
    return f"{x:{'+' if sign else ''}.2%}" if np.isfinite(x) else "—"


def _duration(days):
    # Calendar days as a readable duration
    if pd.isna(days):
        return "Not yet"
    if days < 60:
        return f"{days:.0f} days"
    if days < 730:
        return f"{days / 30.44:.0f} months"
    return f"{days / 365.25:.1f} years"


def _note(c, label, value, note=None, help=None):
    # Metric with a grey note below (dates) instead of a delta
    c.metric(label, value, delta=note, delta_color="off", delta_arrow="off", border=True, help=help)


def _summary(df):
    # Short values (a year, a number): the full dates go in the note below, so the values fit in narrow columns
    s = stats.summary(df)
    st.subheader(":material/summarize: Summary")
    c = st.columns(4)
    _note(c[0], "Rows", f"{s['rows']:,}")
    _note(c[1], "Period", f"{(s['last'] - s['first']).days / 365.25:.1f} years", f"{_date(s['first'])} → {_date(s['last'])}")
    _note(c[2], "Periodicity", s["periodicity"], help=tip("periodicity"))
    _note(c[3], "Rows per year", f"{stats.periods_per_year(df):.0f}", help=tip("rows_per_year"))

    c = st.columns(4)
    missing = s["missing_weekdays"]
    _note(c[0], "Weekdays without data", "—" if missing is None else f"{missing:,}",
          "only for daily data" if missing is None else "holidays included", help=tip("missing_weekdays"))
    gap = s["longest_gap"]
    _note(c[1], "Longest gap", f"{gap[0]} day{'s' * (gap[0] != 1)}" if gap else "—", f"{_date(gap[1])} → {_date(gap[2])}" if gap else None,
          help=tip("longest_gap"))
    real = s["real_high_low_since"]
    _note(c[2], "Real High/Low since", f"{real:%Y}" if real else ("Never" if real is False else "—"),
          _date(real) if real else ("High = Low in every row" if real is False else "no High/Low columns"), help=tip("real_high_low"))
    dividends = {"Not included": ("No", "Adj Close = Close"), "Adjusted": ("Yes", "Adj Close ≠ Close")}.get(s["dividends"], ("—", "no Close column"))
    _note(c[3], "Dividends included", *dividends, help=tip("dividends"))
    return s


def _statistics(df, unit):
    r = stats.return_stats(df)
    st.subheader(":material/monitoring: Statistics")
    c = st.columns(4)
    years = (df["Date"].iloc[-1] - df["Date"].iloc[0]).days / 365.25
    _note(c[0], "Annualised return", _pct(r["annual_return"]),
          f"×{1 + r['total_return']:,.1f} in {years:.0f} years" if np.isfinite(r["total_return"]) else None,
          help=tip("annual_return"))
    _note(c[1], "Volatility", _pct(r["volatility"]), "annualised", help=tip("volatility"))
    _note(c[2], "Max drawdown", _pct(r["max_drawdown"]),
          f"{_date(r['max_drawdown_peak'])} → {_date(r['max_drawdown_trough'])}", help=tip("drawdown"))
    _note(c[3], "Current drawdown", _pct(r["current_drawdown"]), f"max on {_date(r['last_max'])}",
          help=tip("drawdown"))

    c = st.columns(4)
    for col, key, label in ((c[0], "best", f"Best {unit}"), (c[1], "worst", f"Worst {unit}")):
        value = r[key]
        _note(col, label, _pct(value[0], sign=True) if value else "—", _date(value[1]) if value else None,
              help=tip("best_worst"))
    _note(c[2], f"Positive {unit}s", _pct(r["positive_share"]), help=tip("positive_share"))
    longest = r["longest_underwater"]
    _note(c[3], "Longest underwater", _duration(longest[0]) if longest else "—",
          f"{_date(longest[1])} → {_date(longest[2]) if pd.notna(longest[2]) else 'not yet'}" if longest else None,
          help=tip("longest_underwater"))

    episodes = stats.drawdown_episodes(df, top=10)
    st.markdown("**Deepest drawdowns**", help=tip("drawdown_episode"))
    if episodes.empty:
        st.caption("The price never fell below a previous maximum")
        return r
    table = pd.DataFrame({
        "Peak": episodes["Peak"].dt.strftime("%Y-%m-%d"),
        "Trough": episodes["Trough"].dt.strftime("%Y-%m-%d"),
        "Recovery": episodes["Recovery"].dt.strftime("%Y-%m-%d").fillna("Not yet"),
        "Depth": episodes["Depth"] * 100,
        "Decline": episodes["Decline days"].map(_duration),
        "Recovery time": episodes["Recovery days"].map(_duration),
        "Underwater": episodes["Underwater days"].map(_duration),
    })
    cfg = st.column_config
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "Peak": cfg.TextColumn(help="Maximum price before the fall"),
        "Trough": cfg.TextColumn(help="Lowest price of the fall"),
        "Recovery": cfg.TextColumn(help="First date back at the price of the peak"),
        "Depth": cfg.NumberColumn(format="%.1f%%", help="Drawdown at the trough"),
        "Decline": cfg.TextColumn(help="From the peak to the trough"),
        "Recovery time": cfg.TextColumn(help="From the trough to the recovery"),
        "Underwater": cfg.TextColumn(help="From the peak to the recovery (or to the last date, if it has not recovered)"),
    })
    return r


def _charts(feats, unit, volatility):
    st.subheader(":material/show_chart: Charts")
    chart = st.segmented_control("Chart", CHARTS, default=CHARTS[0], required=True, key="dataset_info_chart",
                                 persist_state="session", label_visibility="collapsed")

    if chart == "Returns":
        label = RETURNS_LABEL.get(unit, "Returns per row")
        log_y = st.toggle("Log scale", key="dataset_info_hist_log",
                          help="Logarithmic count of rows: shows the rare extreme returns")
        st.plotly_chart(plot_returns_histogram(feats["Return"], label=label, log_y=log_y), width="stretch")
        st.caption(f"Return of each {unit} against the previous one, over the whole dataset. The dotted lines are the "
                   "mean and one standard deviation each side.")
        return

    # The three charts with dates share the zoom (it stays when switching between them); not rebased to 100
    window, log_y = _chart_zoom("dataset_info", feats["Date"], log=chart == CHARTS[1])
    data = filter_by_date_range(feats, *window) if window else feats
    if chart == "Drawdown":
        fig = plot_drawdown(data)
        note = "How far the price is below its maximum until each date: the strategy buys on these drawdowns."
    elif chart == CHARTS[1]:
        fig = plot_price_ma(data, MA_COL, log_y=log_y)
        note = (f"{MA_COL}: mean of the last {stats.MA_WINDOW} prices (all the prices until then in the first rows), as "
                "the risk control computes it.")
    else:
        fig = plot_volatility(data, volatility)
        note = "Standard deviation of the returns of the last year of each date, annualised."
    _show_zoomable_chart("dataset_info", fig, rebase=False, width="stretch")
    st.caption(note)


def _data(df, feats):
    st.subheader(":material/table_rows: Data")
    first, last = df["Date"].iloc[0].date(), df["Date"].iloc[-1].date()
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    picked = c1.date_input("Dates", value=(first, last), min_value=first, max_value=last, format="YYYY-MM-DD")
    with_features = c2.toggle("Add the computed features", help=f"{', '.join(FEATURE_COLS)} of each row, as in the charts")
    # While only the start of the range is picked, it shows until the last date
    start, end = (tuple(picked) + (last,))[:2] if picked else (first, last)

    table = df.reset_index(drop=True)
    if with_features:
        table = pd.concat([table, feats[FEATURE_COLS]], axis=1)
    view = filter_by_date_range(table, start, end)
    # Shown in % with the same decimals in every row; the CSV keeps the fractions
    shown = view.assign(**{col: view[col] * 100 for col in PCT_COLS if col in view})
    cfg = st.column_config
    st.dataframe(shown, hide_index=True, height=420, width="stretch", column_config={
        "Date": cfg.DateColumn(format="YYYY-MM-DD"),
        "Return": cfg.NumberColumn(format="%.2f%%", help="Return of the row against the previous one"),
        "Drawdown": cfg.NumberColumn(format="%.2f%%", help=tip("drawdown")),
        MA_COL: cfg.NumberColumn(format="%.2f", help=tip("ma200")),
        "Volatility": cfg.NumberColumn(format="%.2f%%", help="Rolling volatility of the last year, annualised"),
    })
    # The CSV is only written when the button is clicked
    st.download_button(f"Download {len(view):,} rows (CSV)", data=lambda: view.to_csv(index=False),
                       file_name=f"dataset_{start:%Y-%m-%d}_{end:%Y-%m-%d}.csv", mime="text/csv",
                       on_click="ignore", icon=":material/download:")


def run():
    if not st.session_state.get('df_loaded', False):
        st.info("Upload a CSV file or download the data from Yahoo Finance")
        st.stop()

    # Everything is computed from the loaded dataset without modifying it
    df = st.session_state["df"]
    s = _summary(df)
    if len(df) < 2:
        st.warning("The dataset needs at least two rows for its statistics and charts")
        return
    unit = ROW_UNIT.get(s["periodicity"], "row")
    feats = stats.features(df)
    r = _statistics(df, unit)
    _charts(feats, unit, r["volatility"])
    _data(df, feats)
