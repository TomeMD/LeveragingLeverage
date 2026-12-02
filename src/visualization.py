import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from math import floor, ceil, log10
from typing import Optional, List

def log_ticks(vmin, vmax):
    # Round values for a logarithmic axis (1, 2, 5 x 10^n), with more steps when there would be fewer than 4 ticks
    # (Plotly's own log ticks label the minor values with a single digit: 2, 3, ..., 9, 10, 2, 3, ...)
    for steps in ((1, 2, 5), (1, 1.5, 2, 3, 5, 7), (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9)):
        ticks = [round(m * 10 ** e, 10) for e in range(floor(log10(vmin)), ceil(log10(vmax)) + 1) for m in steps]
        ticks = [t for t in ticks if vmin <= t <= vmax]
        if len(ticks) >= 4:
            return ticks
    # Narrow range (e.g. a short zoom): evenly spaced round values (step 1, 2, 2.5 or 5 x 10^n, about 5 ticks)
    raw = (vmax - vmin) / 5
    step = min((m * 10 ** floor(log10(raw)) for m in (1, 2, 2.5, 5, 10)), key=lambda x: abs(x - raw))
    return [round(k * step, 10) for k in range(ceil(vmin / step), floor(vmax / step) + 1)]


def set_y_scale(fig, log_y=False):
    # Linear or logarithmic y axis, the logarithmic one with round ticks over the values plotted
    if log_y:
        values = pd.concat([pd.Series(trace.y, dtype=float) for trace in fig.data if trace.y is not None])
        values = values[values > 0]
        fig.update_yaxes(type="log")
        if not values.empty:
            ticks = log_ticks(values.min(), values.max())
            fig.update_yaxes(tickvals=ticks, ticktext=[f"{t:,.6g}" for t in ticks])
    return fig


def normalized_title(first_date):
    # Title of a y axis rebased to 100 at its first date
    return f"Normalized value (100 = {pd.Timestamp(first_date):%Y-%m-%d})"


def plot_timeseries(df: pd.DataFrame, date_col: str, value_col: str, title: Optional[str] = None, log_y: bool = False,
                    normalize: bool = False):
    df_sorted = df.sort_values(date_col)
    y_title = value_col
    if normalize:
        # Rebased to 100 at the first date (when zoomed in)
        df_sorted = df_sorted.assign(**{value_col: df_sorted[value_col] / df_sorted[value_col].iloc[0] * 100})
        y_title = normalized_title(df_sorted[date_col].iloc[0])
    fig = px.line(df_sorted, x=date_col, y=value_col, title=title or f"{value_col} over time")
    fig.update_layout(xaxis_title=date_col, yaxis_title=y_title, height=450, template="plotly_white")
    set_y_scale(fig, log_y)
    fig.update_yaxes(tickformat=".2f", showgrid=True)
    return fig


def plot_combined_original_and_leveraged(orig: pd.DataFrame, leveraged: pd.DataFrame,
                                         date_col: str = "Date", value_col_orig: str = "Adj Close",
                                         value_col_lev: str = "Adj Close", title: Optional[str] = None, log_y: bool = False):
    """
    Crea una figura con ambas series en el mismo eje y (misma unidad) — útil para comparar NAVs.
    Acepta que los DataFrames tengan las mismas fechas; en caso contrario hace un merge por date_col.
    """
    o = orig[[date_col, value_col_orig]].rename(columns={value_col_orig: "Original"})
    l = leveraged[[date_col, value_col_lev]].rename(columns={value_col_lev: "Leveraged"})
    merged = pd.merge(o, l, on=date_col, how="inner").sort_values(date_col)
    merged = merged.reset_index(drop=True)

    # Normalize both series to 100 at the first date
    for col in ["Original", "Leveraged"]:
        base = merged[col].iloc[0] if len(merged) > 0 else 0.0
        if base != 0.0:
            merged[col] = merged[col] / base * 100

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=merged[date_col], y=merged["Original"], mode='lines', name='Original'))
    fig.add_trace(go.Scatter(x=merged[date_col], y=merged["Leveraged"], mode='lines', name='Leveraged'))
    y_title = normalized_title(merged[date_col].iloc[0]) if len(merged) > 0 else "Normalized value"
    fig.update_layout(title=title or "Original vs Leveraged", xaxis_title=date_col, yaxis_title=y_title, height=500, template="plotly_white")
    set_y_scale(fig, log_y)
    return fig