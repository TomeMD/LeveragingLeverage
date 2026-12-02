import streamlit as st
import pandas as pd
from datetime import date
from src.utils.utils import _get_settings, _chart_zoom, _show_zoomable_chart
from src.datasets.dates import filter_by_date_range, get_date_bounds
from src.datasets.leverage import leverage_dataset
from src.backtest.utils import plot_backtest, translate_operation_days_to_dates, plot_wallet_chart
from src.glossary.terms import tip
from src.backtest.metrics import compute_metrics
from src.backtest.strategy.builders import STRATEGY_BUILDERS
from src.evaluation.configs import ENTRY_THRESHOLDS_SPACE
from src.settings.config import section_values

def thresholds_df_to_dict(df):
    thresholds = {}
    for _, row in df.iterrows():
        if pd.isna(row["drawdown"]) or pd.isna(row["buy_pct"]) or pd.isna(row["asset"]):
            continue
        thresholds[float(row["drawdown"])] = (float(row["buy_pct"]), str(row["asset"]))

    if any(d >= 0 for d in thresholds):
        st.error("Drawdowns must be negative values")
        st.stop()

    if any(p <= 0 or p > 1 for p, _ in thresholds.values()):
        st.error("Buy percentage must be between 0 and 1")
        st.stop()

    return dict(sorted(thresholds.items(), reverse=True))


def create_entry_thresholds_input():
    st.markdown("#### Entry thresholds", help=tip("entry_thresholds"))

    thresholds_key = st.selectbox(
        "Select predefined template",
        options=sorted(list(ENTRY_THRESHOLDS_SPACE.keys()))
    )

    data = [{"drawdown": k, "buy_pct": v[0], "asset": v[1]} for k, v in ENTRY_THRESHOLDS_SPACE[thresholds_key].items()]
    default_thresholds_df = pd.DataFrame(data)

    thresholds_df = st.data_editor(
        default_thresholds_df,
        num_rows="dynamic",
        width='stretch',
        column_config={
            "drawdown": st.column_config.NumberColumn(
                "Drawdown",
                help="Negative value, e.g. -0.2 = -20%",
                format="%.2f",
            ),
            "buy_pct": st.column_config.NumberColumn(
                "% of total to buy",
                help="Fraction of initial capital (0.1 = 10%)",
                format="%.2f",
            ),
            "asset": st.column_config.SelectboxColumn(
                "Asset",
                options=["x1", "x2", "x3"],
            ),
        },
    )
    return thresholds_df_to_dict(thresholds_df)


def create_yields_input(entry_thresholds):
    assets = sorted({asset for _, asset in entry_thresholds.values()})
    yield_targets = {}
    yield_values = {}
    st.markdown("#### Yield targets", help=tip("yield_target"))
    for asset in assets:
        with st.container():
            target_type = st.selectbox(
                f"{asset} – Yield target type",
                options=["auto", "num", "none"],
                key=f"yield_type_{asset}",
                help=tip("yield_target"),
                format_func=lambda k: {
                    "num": "Numerical value",
                    "auto": "Automatic yield based on current drawdown",
                    "none": "No yield target (only accumulate)",
                }[k]
            )

            yield_targets[asset] = target_type

            if target_type == "num":
                value = st.number_input(
                    f"{asset} – Yield value",
                    min_value=0.0,
                    step=0.01,
                    value=0.5,
                    key=f"yield_value_{asset}",
                )
                yield_values[asset] = value
            else:
                yield_values[asset] = None

    return yield_targets, yield_values


def render_backtest_result(strategy_params, input_dfs, result, costs):
    # Unpack strategy parameters
    initial_capital, strategy_key, entry_thresholds, rotate, risk_control, yield_targets, yield_values, debt_yield, allow_fractional = strategy_params

    # Translate operations tracked days to DataFrame dates, in order to plot them properly in the X-axis
    x1 = input_dfs["x1"]
    translated_ops = translate_operation_days_to_dates(st.session_state["df"], result)

    # Plot input DataFrames with the performed operations (buy, rotate and sell); zoomed in, from the first date of the window
    window, log_y = _chart_zoom("backtest", x1["Date"])
    shown = {a: filter_by_date_range(input_dfs[a], *window) if window else input_dfs[a] for a in ("x1", "x2", "x3")}
    fig = plot_backtest(shown["x1"], shown["x2"], shown["x3"], translated_ops, log_y=log_y)
    _show_zoomable_chart("backtest", fig, width='stretch')

    st.subheader(":material/analytics: Analysis of results")
    assets = []
    invested_value = 0.0
    for asset in result["assets"]:
        invested = result[asset].get_invested_eur()
        value = result[asset].get_invested_value()
        invested_value += value
        assets.append((asset, invested, value))

    cash = result["cash"]
    total_value = cash + invested_value

    # Compute final metrics over the whole backtest period (the chart zoom only changes what is shown)
    metrics = compute_metrics(result, x1, initial_capital, debt_yield, costs["fee_pct"], costs["min_fee"])

    # Final value of the strategy and of the base scenario, with their debt cost in red (3 per row so the amounts fit)
    c1, c2, c3 = st.columns(3)
    c1.metric("Total value", f"{total_value:,.2f} €", delta=f"{-result['debt_cost']:,.2f} € debt · {result['debt_time']} d", delta_color="red", delta_arrow="down", border=True,
              help=tip("gross_value") + " Below: its debt cost and days with debt.")
    c2.metric("Base scenario", f"{metrics['base_scenario']:,.2f} €", delta=f"{-metrics['base_debt_cost']:,.2f} € debt · {metrics['base_debt_time']} d", delta_color="red", delta_arrow="down", border=True,
              help=tip("base_scenario") + " Below: its debt cost and days with debt.")
    c3.metric("Fees", f"{result['fees_paid']:,.2f} €", border=True, help=tip("fees"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("CAGR", f"{metrics['cagr']:,.2%}", border=True, help=tip("cagr"))
    c2.metric("Adjusted CAGR", f"{metrics['adjusted_cagr']:,.2%}", border=True, help=tip("adjusted_cagr"))
    c3.metric("Time Under Water", f"{metrics['tuw']:,.2%}", border=True, help=tip("tuw"))
    c4.metric("Base CAGR", f"{metrics['base_cagr']:,.2%}", border=True, help=tip("base_cagr"))

    # Wallet composition at the end of the period
    c1, c2 = st.columns([1, 2])
    c1.metric("Cash", f"{cash:,.2f} €", border=True, help=tip("cash"))
    c1.metric("Assets value", f"{invested_value:,.2f} €", border=True, help=tip("assets_value"))
    c2.plotly_chart(plot_wallet_chart(assets), width='stretch')


def update_data(start_date, end_date, df, ter):
    # Cached input data is removed from session state when a new dataset is loaded (see _set_dataset)
    _data = {}
    start_dt, end_dt = pd.to_datetime(start_date), pd.to_datetime(end_date)
    if end_dt < start_dt:
        st.error("End date must be later than the start date")
        st.stop()

    if st.session_state.get('data_params', ()) != (start_date, end_date, ter):
        _data["x1"] = filter_by_date_range(df, start_dt, end_dt)
        _data["x2"] = leverage_dataset(_data["x1"], L=2, knockout_zero=True, ter_annual=ter)
        _data["x3"] = leverage_dataset(_data["x1"], L=3, knockout_zero=True, ter_annual=ter)
        st.session_state.backtest_data = _data
        st.session_state.data_params = (start_date, end_date, ter)
    else:
        _data = st.session_state.backtest_data

    # A backtest needs at least two rows
    if len(_data["x1"]) < 2:
        first, last = get_date_bounds(df)
        st.error(f"Not enough data between the selected dates. The loaded dataset goes from {first:%Y-%m-%d} to {last:%Y-%m-%d}")
        st.stop()

    return _data


def run():

    if not st.session_state.get('df_loaded', False):
        st.info("Upload a CSV file or download the data from Yahoo Finance")
        st.stop()

    df = st.session_state["df"]
    settings = _get_settings()

    # Parameters (initial capital and debt yield start from the global settings)
    c1, c2, c3, c4 = st.columns(4)
    initial_capital = c1.number_input("Initial capital", 1_000, 1_000_000, settings.initial_capital)
    debt_yield = c2.number_input("Debt yield", min_value=0.0000, max_value=1.0000, step=0.0001, value=settings.debt_yield, format="%0.4f")
    start_date = c3.date_input("Start date", value=date(2000, 1, 1), min_value=date(1900, 1, 1))
    end_date = c4.date_input("End date", value=date(2010, 12, 31), min_value=date(1900, 1, 1))

    # Strategy: entry thresholds and yield targets side by side, and the switches in one row
    with st.container(border=True):
        strategy_key = st.selectbox("Investment strategy", options=list(STRATEGY_BUILDERS.keys()),
                                    format_func=lambda k: {"thresholds": "Threshold-based buys + Yield-based sales"}[k])
        thresholds_col, yields_col = st.columns(2, gap="large")
        with thresholds_col:
            entry_thresholds = create_entry_thresholds_input()
        with yields_col:
            yield_targets, yield_values = create_yields_input(entry_thresholds)
        c1, c2, c3 = st.columns(3)
        rotate = c1.toggle("Rotate between leverage factors", value=False, help=tip("rotate"))
        risk_control = c2.toggle("Risk control", value=False, help=tip("risk_control"))
        allow_fractional = c3.toggle("Allow fractional shares", value=True, help=tip("allow_fractional"))

    # Get input data for the selected dates (cached while dates do not change)
    input_dfs = update_data(start_date, end_date, df, settings.ter)

    strategy_params = (initial_capital, strategy_key, entry_thresholds, rotate, risk_control, yield_targets, yield_values, debt_yield, allow_fractional)
    dates = (start_date, end_date)
    # TER, fees and minimum trade are only set in the Settings page
    costs = section_values(settings, "costs")

    st.caption(f"TER {settings.ter:.2%}, fees {settings.fee_pct:.2%} (min. {settings.min_fee:,.2f} €), "
               f"minimum trade {settings.min_trade_value:,.2f} €. You can change them in :material/settings: Settings.")

    # Run backtest if button is pressed (building the strategy is cheap, so it is always rebuilt)
    if st.button("Run backtest", icon=":material/play_arrow:"):
        with st.spinner("Doing a really hard work to backtest your strategy..."):
            strategy = STRATEGY_BUILDERS[strategy_key](initial_capital, entry_thresholds, input_dfs, rotate, risk_control, yield_targets, yield_values, debt_yield, allow_fractional,
                                                       fee_pct=costs["fee_pct"], min_fee=costs["min_fee"], min_trade_value=costs["min_trade_value"])
            # Save the result together with the parameters and data used, so it is always rendered consistently
            st.session_state.backtest_run = {"params": strategy_params, "dates": dates, "costs": costs, "inputs": input_dfs, "result": strategy.backtest()}
            # The chart of a new run shows all its dates
            st.session_state.get("chart_zoom", {}).pop("backtest", None)

    # Show results of the last run
    last_run = st.session_state.get("backtest_run")
    if last_run is None:
        st.info("Run backtest to see results")
        return

    # If strategy parameters, dates or costs (Settings) have changed since the last run display a warning
    if last_run["params"] != strategy_params or last_run["dates"] != dates or last_run["costs"] != costs:
        st.warning("Parameters have changed since the last run. Press **Run backtest** to update the results.")

    render_backtest_result(last_run["params"], last_run["inputs"], last_run["result"], last_run["costs"])