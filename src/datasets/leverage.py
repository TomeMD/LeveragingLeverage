import pandas as pd
from src.settings.config import DEFAULTS


def leverage_dataset(df, L=5, knockout_zero=True, ter_annual=DEFAULTS.ter, trading_days=252):
    # Get prices from original dataset as a Pandas Series
    prices = pd.Series(df["Adj Close"])
    # Create new Series with the price percentage change (daily returns)
    daily_returns = prices.pct_change().fillna(0.0)
    # Compute leveraged performance
    leveraged_daily_returns = L * daily_returns
    # Add base 1 to make compounding effect
    factor = 1 + leveraged_daily_returns

    # Apply daily TER cost
    if ter_annual > 0:
        daily_fee = 1 - ter_annual / trading_days
        factor *= daily_fee

    if knockout_zero:
        # Look for negative returns and limit them to zero
        factor = factor.where(factor > 0.0, 0.0)
        # Create a mask with the first value equal to zero
        # Use cummax to ensure all values after first 0 are included
        zero_mask = (factor == 0.0).cummax()
        # After ETP arrives value 0, it "dissappears"
        factor[zero_mask] = 0.0

    # Get initial price from original dataset
    initial_nav = 1.0  # df['Adj Close'].iloc[0]
    # Accumulate all the performances starting on initial price (compound effect)
    nav = initial_nav * factor.cumprod()

    return pd.DataFrame({"Date": df["Date"], "Days": df["Days"], "Og Adj Close": df['Adj Close'], "Adj Close": nav})
