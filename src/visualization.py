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

# Charts of the Dataset Info page (features computed by src.datasets.stats)
def plot_drawdown(df: pd.DataFrame, date_col: str = "Date"):
    # Drawdown of each date from the maximum price until then (negative, 0 at a new maximum)
    fig = go.Figure(go.Scatter(x=df[date_col], y=df["Drawdown"] * 100, mode="lines", fill="tozeroy", name="Drawdown",
                               line=dict(color="#d62728", width=1), hovertemplate="%{x|%Y-%m-%d}: %{y:.2f}%<extra></extra>"))
    fig.update_layout(title="Drawdown from the maximum", xaxis_title=date_col, yaxis_title="Drawdown (%)", height=450,
                      template="plotly_white")
    fig.update_yaxes(ticksuffix="%", showgrid=True)
    return fig


def plot_price_ma(df: pd.DataFrame, ma_col: str, date_col: str = "Date", value_col: str = "Adj Close", log_y: bool = False):
    # Price with its moving average (the one the risk control of the strategy uses)
    fig = go.Figure([go.Scatter(x=df[date_col], y=df[value_col], mode="lines", name=value_col),
                     go.Scatter(x=df[date_col], y=df[ma_col], mode="lines", name=ma_col, line=dict(dash="dot"))])
    fig.update_layout(title=f"Price and {ma_col}", xaxis_title=date_col, yaxis_title=value_col, height=450,
                      template="plotly_white", hovermode="x unified")
    set_y_scale(fig, log_y)
    return fig


def plot_volatility(df: pd.DataFrame, average: float, date_col: str = "Date"):
    # Rolling annualised volatility, with the volatility of the whole dataset as a reference line
    fig = go.Figure(go.Scatter(x=df[date_col], y=df["Volatility"] * 100, mode="lines", name="Rolling volatility",
                               hovertemplate="%{x|%Y-%m-%d}: %{y:.1f}%<extra></extra>"))
    fig.add_hline(y=average * 100, line_dash="dot", annotation_text=f"Whole dataset: {average:.1%}",
                  annotation_position="top left")
    fig.update_layout(title="Rolling volatility (1 year, annualised)", xaxis_title=date_col,
                      yaxis_title="Volatility (%)", height=450, template="plotly_white")
    fig.update_yaxes(ticksuffix="%", rangemode="tozero", showgrid=True)
    return fig


def plot_returns_histogram(returns: pd.Series, label: str = "Daily returns", log_y: bool = False):
    # Distribution of the returns, with the mean and one standard deviation each side
    values = returns.dropna() * 100
    fig = go.Figure(go.Histogram(x=values, nbinsx=200, name=label, hovertemplate="%{x}%: %{y} rows<extra></extra>"))
    mean, std = values.mean(), values.std()
    for x, text in ((mean, "mean"), (mean - std, "-1σ"), (mean + std, "+1σ")):
        fig.add_vline(x=x, line_dash="dot", line_width=1, annotation_text=text, annotation_position="top")
    fig.update_layout(title=f"Distribution of the {label.lower()}", xaxis_title="Return (%)",
                      yaxis_title="Rows", height=450, template="plotly_white", bargap=0.05)
    fig.update_xaxes(ticksuffix="%")
    if log_y:
        fig.update_yaxes(type="log")
    return fig
