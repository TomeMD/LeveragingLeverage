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

from src.datasets.dates import filter_by_date_range
from src.datasets.leverage import leverage_dataset
from src.backtest.metrics import compute_metrics
from src.settings.config import DEFAULTS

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


def retrieve_backtest_results(strategy, input_data, settings):
    result = strategy.backtest()

    # Add final metrics (gross value, normalised TUW, CAGRs and baseline scenario)
    result.update(compute_metrics(result, input_data["x1"], settings.initial_capital, settings.debt_yield, settings.fee_pct, settings.min_fee))

    return result


def get_periods_coverage(df, periods):
    # Fraction of each period (in calendar days) covered by the dataset, 0.0 if it has less than two rows
    coverage = {}
    for period_name, (start, end) in periods.items():
        start_dt, end_dt = pd.to_datetime(start), pd.to_datetime(end)
        dates = filter_by_date_range(df, start_dt, end_dt)['Date']
        coverage[period_name] = (dates.max() - dates.min()).days / (end_dt - start_dt).days if len(dates) >= 2 else 0.0
    return coverage


def get_input_data(config_assets, df, start, end, ter=DEFAULTS.ter):
    input_data = {"x1": filter_by_date_range(df, start, end)}
    for asset in config_assets:
        if asset == "x1":
            continue
        input_data[asset] = leverage_dataset(input_data["x1"], L=float(asset[1:]), knockout_zero=True, ter_annual=ter)
    return input_data


def get_periods_data(df, periods, ter=DEFAULTS.ter):
    # Filter the dataset and build the leveraged assets only once per period (shared by all configurations)
    periods_data = {}
    for period_name, (start, end) in periods.items():
        input_data = get_input_data(ASSETS, df, start, end, ter)
        # Skip periods without data (a backtest needs at least two rows)
        if len(input_data["x1"]) >= 2:
            periods_data[period_name] = input_data
    return periods_data


def evaluate_threshold_config(strategy_builder, periods_data, config_values, settings=DEFAULTS) -> pd.DataFrame:
    # Dynamic values
    entry_thresholds = config_values["thresholds"]
    rotate = config_values["rotate"]
    risk_control = config_values["risk_control"]
    yield_targets = config_values["yield_targets"]
    yield_values = config_values["yield_values"]

    summaries = []
    for period_name, input_data in periods_data.items():
        # Initialise strategy
        strategy = strategy_builder(settings.initial_capital, entry_thresholds, input_data, rotate, risk_control, yield_targets, yield_values,
                                    settings.debt_yield, log_enabled=False, fee_pct=settings.fee_pct, min_fee=settings.min_fee,
                                    min_trade_value=settings.min_trade_value)

        # Backtest strategy and retrieve results
        metrics = retrieve_backtest_results(strategy, input_data, settings)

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
def _init_worker(strategy_builder, periods_data, settings):
    _worker_data["strategy_builder"] = strategy_builder
    _worker_data["periods_data"] = periods_data
    _worker_data["settings"] = settings


def _evaluate_config_in_worker(config_values):
    return evaluate_threshold_config(_worker_data["strategy_builder"], _worker_data["periods_data"], config_values, _worker_data["settings"])


def evaluate_all_configurations(strategy_builder, configs, periods, df, settings=DEFAULTS, max_workers=None):
    # Input data is computed once for each period
    periods_data = get_periods_data(df, periods, settings.ter)

    # One process per CPU by default
    cpu_count = getattr(os, "process_cpu_count", os.cpu_count)
    workers = max_workers or cpu_count() or 1

    # Sequential evaluation (useful for debugging, breakpoints do not work inside worker processes)
    if workers == 1:
        return {name: evaluate_threshold_config(strategy_builder, periods_data, config, settings) for name, config in configs.items()}

    # Configurations are independent, so they are evaluated in parallel processes (one per CPU core by default).
    # Periods data is sent once to each process (initializer), not with every configuration
    chunksize = max(1, len(configs) // (4 * workers))
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(strategy_builder, periods_data, settings)) as pool:
        results = pool.map(_evaluate_config_in_worker, configs.values(), chunksize=chunksize)
        return dict(zip(configs.keys(), results))
