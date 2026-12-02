import streamlit as st
import pandas as pd
import os

from src.paths import DATA_DIR, LOGS_DIR
from src.settings.config import Settings

# Session state keys computed from the loaded dataset (they must be removed when the dataset changes)
DERIVED_KEYS = ['leveraged_df', 'leveraged_created', 'available_plots', 'backtest_data', 'data_params',
                'backtest_run', 'evaluation_results', 'evaluation_settings', 'evaluation_periods_used', 'chart_zoom']

# Zoom buttons above the charts with dates: months shown back from the last date (None: all the dates)
ZOOM_PERIODS = {"1M": 1, "6M": 6, "1Y": 12, "5Y": 60, "All": None}
ZOOM_HINT = ("Drag a box on the chart to zoom in on those dates{}. "
             "The buttons show the last months or years, and All the whole period.")


def _add_available_plot(title):
    plots = st.session_state.setdefault('available_plots', [])
    if title not in plots:
        plots.append(title)


def _get_settings():
    # Global settings of the session (edited in the Settings page, the defaults until then)
    return st.session_state.setdefault('settings', Settings())


def _set_dataset(df):
    # Remove everything computed with the previous dataset
    for k in DERIVED_KEYS:
        st.session_state.pop(k, None)
    st.session_state['df'] = df
    st.session_state['df_loaded'] = True


def _reset_session():
    for k in ['df', 'df_loaded', 'csv_file_id'] + DERIVED_KEYS:
        st.session_state.pop(k, None)


def _clear_dir(d):
    if os.path.isdir(d):
        for f in os.listdir(d):
            file_path = d / f
            if os.path.isfile(file_path):
                os.remove(file_path)


def _clear_logs():
    _clear_dir(LOGS_DIR)


def _clear_data():
    _clear_dir(DATA_DIR)


def _clear_data_and_logs():
    _clear_data()
    _clear_logs()


def _chart_zoom(name, dates, log=True):
    """Zoom controls above a chart with dates: period buttons and log scale (only if log). Returns the window of dates
    to draw, (start, end) or None for all of them, and whether the y axis is logarithmic. A box drawn on the chart
    (see _show_zoomable_chart) also sets the window."""
    boxes = st.session_state.setdefault("chart_zoom", {})
    period_key = f"{name}_period"
    st.session_state.setdefault(period_key, "All")

    def on_period():
        # A period button replaces the box zoom (clicking the selected button again goes back to All)
        boxes.pop(name, None)
        if st.session_state[period_key] is None:
            st.session_state[period_key] = "All"

    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    period = c1.segmented_control("Period", list(ZOOM_PERIODS), key=period_key, on_change=on_period, label_visibility="collapsed")
    log_y = log and c2.toggle("Log scale", key=f"{name}_log_y",
                              help="Logarithmic y axis: the same percentage change looks the same at any level")

    first, last = dates.min(), dates.max()
    if name in boxes:
        window = boxes[name]
    elif ZOOM_PERIODS.get(period):
        window = (max(first, last - pd.DateOffset(months=ZOOM_PERIODS[period])), last)
    else:
        window = None
    # A window with less than two dates (e.g. drawn on a previous backtest) shows all the dates
    if window is not None and ((dates >= window[0]) & (dates <= window[1])).sum() < 2:
        boxes.pop(name, None)
        window = None
    return window, log_y


def _show_zoomable_chart(name, fig, rebase=True, **kwargs):
    # Plotly chart where a box drawn with the mouse zooms in: Streamlit draws it again with only those dates
    # (the zoom of Plotly itself only changes the axes, it cannot rebase the values to the new first date).
    # rebase only changes the hint below the chart: the caller draws the values rebased or not
    version = st.session_state.get(f"{name}_chart_version", 0)
    key = f"{name}_chart_{version}"

    def on_select():
        box = st.session_state[key]["selection"]["box"]
        if box:
            start, end = sorted(pd.Timestamp(x) for x in box[0]["x"])
            st.session_state["chart_zoom"][name] = (start, end)
            st.session_state[f"{name}_period"] = None  # No period button selected while zoomed in with a box
            st.session_state[f"{name}_chart_version"] = version + 1  # New chart widget, without the box drawn

    fig.update_layout(dragmode="select")
    # Plotly's own zoom tools are removed: they do not rebase the values
    st.plotly_chart(fig, key=key, on_select=on_select, selection_mode="box", config={
        "modeBarButtonsToRemove": ["zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d", "autoScale2d"]}, **kwargs)
    st.caption(ZOOM_HINT.format(", rebased to 100 at the first one" if rebase else ""))
