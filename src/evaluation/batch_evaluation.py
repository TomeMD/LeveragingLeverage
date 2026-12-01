"""
Batch evaluation of multiple entry_threshold configurations over multiple historical periods.

This module is meant to be IMPORTED and called from Streamlit.
It does NOT contain Streamlit code itself.

Expected responsibilities:
- Iterate over threshold configurations (list[pd.DataFrame])
- Iterate over predefined periods
- Run the backtest engine you already have
- Aggregate results into clean summary tables

You only need to adapt ONE function call:
    run_backtest_for_period(...)
so it connects with your existing backtest logic.
"""

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import pandas as pd

from src.utils.utils import _leverage_dataset
from src.backtest.metrics import compute_metrics

# ============================================================
# Static configuration values
# ============================================================
INITIAL_CAPITAL = 10000
DEBT_YIELD = 0.0325
# Assets built for every period, the same ones the Backtest page builds (rotation goes to the previous factor of this list)
ASSETS = ["x1", "x2", "x3"]


@dataclass
class BacktestSummary:
    period: str
    cash: float
    fees: float
    debt_cost: float
    debt_time: int
    gross_value: float
    tuw: float
    cagr: float
    adjusted_cagr: float
    base_debt_time: int
    base_debt_cost: float
    base_scenario: float
    base_cagr: float


def retrieve_backtest_results(strategy, input_data):
    result = strategy.backtest()

    # Add final metrics (gross value, normalised TUW, CAGRs and baseline scenario)
    result.update(compute_metrics(result, input_data["x1"], INITIAL_CAPITAL, DEBT_YIELD))

    return result


def get_periods_coverage(df, periods):
    # Fraction of each period (in calendar days) covered by the dataset, 0.0 if it has less than two rows
    coverage = {}
    for period_name, (start, end) in periods.items():
        start_dt, end_dt = pd.to_datetime(start), pd.to_datetime(end)
        dates = df.loc[(df['Date'] >= start_dt) & (df['Date'] <= end_dt), 'Date']
        coverage[period_name] = (dates.max() - dates.min()).days / (end_dt - start_dt).days if len(dates) >= 2 else 0.0
    return coverage


def get_input_data(config_assets, df, start_dt, end_dt):
    input_data = {"x1": df[(df['Date'] >= start_dt) & (df['Date'] <= end_dt)].copy()}
    for asset in config_assets:
        if asset == "x1":
            continue
        input_data[asset] = _leverage_dataset(input_data["x1"], L=float(asset[1:]), knockout_zero=True)
    return input_data


def get_periods_data(df, periods):
    # Filter the dataset and build the leveraged assets only once per period (shared by all configurations)
    periods_data = {}
    for period_name, (start, end) in periods.items():
        input_data = get_input_data(ASSETS, df, pd.to_datetime(start), pd.to_datetime(end))
        # Skip periods without data (a backtest needs at least two rows)
        if len(input_data["x1"]) >= 2:
            periods_data[period_name] = input_data
    return periods_data


def evaluate_threshold_config(strategy_builder, periods_data, config_values) -> pd.DataFrame:
    # Dynamic values
    entry_thresholds = config_values["thresholds"]
    rotate = config_values["rotate"]
    risk_control = config_values["risk_control"]
    yield_targets = config_values["yield_targets"]
    yield_values = config_values["yield_values"]

    summaries = []
    for period_name, input_data in periods_data.items():
        # Initialise strategy
        strategy = strategy_builder(INITIAL_CAPITAL, entry_thresholds, input_data, rotate, risk_control, yield_targets, yield_values, DEBT_YIELD, log_enabled=False)

        # Backtest strategy and retrieve results
        metrics = retrieve_backtest_results(strategy, input_data)

        summaries.append(
            BacktestSummary(
                period=period_name,
                cash=metrics["cash"],
                fees=metrics["fees_paid"],
                debt_cost=metrics["debt_cost"],
                debt_time=metrics["debt_time"],
                gross_value=metrics["gross_value"],
                cagr=metrics["cagr"],
                adjusted_cagr=metrics["adjusted_cagr"],
                tuw=metrics["tuw"],
                base_debt_time=metrics["base_debt_time"],
                base_debt_cost=metrics["base_debt_cost"],
                base_scenario=metrics["base_scenario"],
                base_cagr=metrics["base_cagr"],
            )
        )
    return pd.DataFrame([s.__dict__ for s in summaries])


# Data shared by all the configurations evaluated in a worker process (set once per process by _init_worker)
_worker_data = {}

# Reduce data serialization as the objects are transferred to processes memory once
def _init_worker(strategy_builder, periods_data):
    _worker_data["strategy_builder"] = strategy_builder
    _worker_data["periods_data"] = periods_data


def _evaluate_config_in_worker(config_values):
    return evaluate_threshold_config(_worker_data["strategy_builder"], _worker_data["periods_data"], config_values)


def evaluate_all_configurations(strategy_builder, configs, periods, df, max_workers=None):
    # Input data is computed once for each period
    periods_data = get_periods_data(df, periods)

    # Sequential evaluation (useful for debugging, breakpoints do not work inside worker processes)
    workers = max_workers or os.process_cpu_count()
    if workers == 1:
        return {name: evaluate_threshold_config(strategy_builder, periods_data, config) for name, config in configs.items()}

    # Configurations are independent, so they are evaluated in parallel processes (one per CPU core by default).
    # Periods data is sent once to each process (initializer), not with every configuration
    chunksize = max(1, len(configs) // (4 * workers))
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(strategy_builder, periods_data)) as pool:
        results = pool.map(_evaluate_config_in_worker, configs.values(), chunksize=chunksize)
        return dict(zip(configs.keys(), results))
