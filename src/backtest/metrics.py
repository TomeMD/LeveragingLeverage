from src.backtest.strategy.Asset import Asset
from src.settings.config import DEFAULTS


def _cagr(value, initial_capital, days):
    return (max(value, 0.0) / initial_capital) ** (365 / days) - 1


def compute_metrics(result, x1, initial_capital, debt_yield, fee_pct=DEFAULTS.fee_pct, min_fee=DEFAULTS.min_fee):
    """
    Compute the final metrics of a backtest result (Wallet.to_dict()) over the whole backtest period.
    x1 is the base asset DataFrame used to run the backtest.
    """
    # Get elapsed time and price movement over period
    first_price = x1.loc[x1['Date'].idxmin(), 'Adj Close']
    last_price = x1.loc[x1['Date'].idxmax(), 'Adj Close']
    elapsed_days = int(x1['Days'].max() - x1['Days'].min())
    if elapsed_days <= 0:
        raise ValueError("Backtest period must contain at least two different days")

    # Strategy metrics
    gross_value = result["cash"] + sum(result[a].get_invested_value() for a in result["assets"])
    net_value = gross_value - result["debt_cost"] - result["fees_paid"]
    debt_time = result["debt_time"]

    # Baseline scenario: buy and hold x1 with the whole capital borrowed during the whole period (paying one buy fee)
    base_scenario = initial_capital * last_price / first_price
    base_debt_cost = initial_capital * elapsed_days * (debt_yield / 360)
    base_net_value = base_scenario - base_debt_cost - Asset.compute_fees(initial_capital, fee_pct, min_fee)

    return {
        "gross_value": gross_value,
        "net_value": net_value,
        "tuw": result["tuw"] / elapsed_days,  # Normalise value as a percentage of total number of days
        "cagr": _cagr(net_value, initial_capital, elapsed_days),
        # If there was never debt (no buys), adjusted CAGR falls back to CAGR
        "adjusted_cagr": _cagr(net_value, initial_capital, debt_time if debt_time > 0 else elapsed_days),
        "base_scenario": base_scenario,
        "base_debt_time": elapsed_days,
        "base_debt_cost": base_debt_cost,
        "base_cagr": _cagr(base_net_value, initial_capital, elapsed_days),
    }
