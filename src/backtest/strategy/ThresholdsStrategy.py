import os
import numpy as np

from src.paths import LOGS_DIR
from src.backtest.strategy.Strategy import Strategy
from src.backtest.strategy.Asset import Asset
from src.backtest.strategy.Wallet import Wallet
from src.settings.config import DEFAULTS


class ThresholdsStrategy(Strategy):

    def __init__(self, initial_capital, entry_thresholds, input_dfs, rotate, risk_control, yield_targets, yield_values, debt_yield, allow_fractional=True, log_enabled=True,
                 fee_pct=DEFAULTS.fee_pct, min_fee=DEFAULTS.min_fee, min_trade_value=DEFAULTS.min_trade_value):
        super().__init__("Thresholds", initial_capital, input_dfs)
        # Sort thresholds from the smallest to the biggest drawdown
        self.entry_thresholds = dict(sorted(entry_thresholds.items(), reverse=True))
        self.rotate = rotate
        # Assets of this configuration sorted by leverage factor (e.g., x1, x3, x10)
        self.assets = sorted({asset for _, asset in entry_thresholds.values()}, key=lambda a: float(a[1:]))
        self.yield_targets = yield_targets
        self.yield_values = yield_values
        self.debt_yield = debt_yield
        self.max_pcts = {}
        self.risk_control = risk_control
        self.pause_x3 = False
        self.min_dd_seen = 0.0
        self.allow_fractional = allow_fractional
        # Trading costs of every asset (fees and minimum trade)
        self.trading_costs = {"fee_pct": fee_pct, "min_fee": min_fee, "min_trade_value": min_trade_value}

        # Maximum percentage of initial capital that can be invested in each asset
        for buy_pct, buy_type in self.entry_thresholds.values():
            self.max_pcts[buy_type] = max(self.max_pcts.get(buy_type, 0.0), buy_pct)

        # Initialise logs directory (logs can be disabled, e.g. in batch evaluations, where they slow down every run)
        self.log_path = None
        if log_enabled:
            LOGS_DIR.mkdir(exist_ok=True)
            self.log_path = LOGS_DIR / "thresholds.log"

    def get_prev_factor(self, lev_factor):
        # Previous leverage factor among the assets of this configuration (e.g. x3 -> x1 if there is no x2)
        return self.assets[max(0, self.assets.index(lev_factor) - 1)]

    def has_higher_low(self, prices, t, lookback=120):
        if t < lookback + 2:
            return False

        # Check from t - (lookback + 1) to t, we use (lookback +1) to check an earlier minimum
        window = prices[t-(lookback+1):(t+1)]

        # Create arrays shifted +1 and -1 position
        prev = window[:-2]
        curr = window[1:-1]
        next_ = window[2:]

        # Take all the values t that are lower than then previous (t-1) and next (t+1) values (local minimum)
        local_min_mask = (curr < prev) & (curr < next_)
        local_mins = curr[local_min_mask]

        if len(local_mins) < 2:
            return False

        # Check if the last minimum t is higher than the previous one t-1, indicating the trend may have changed
        return local_mins[-1] > local_mins[-2]

    def update_x3_pause_state(self, dd, prices, ma200, t):
        self.min_dd_seen = min(self.min_dd_seen, dd)
        price = prices[t]

        # Pause x3 buys when a high risk situation is detected
        if not self.pause_x3:
            if dd <= -0.35 and price < ma200 and not self.has_higher_low(prices, t):
                self.pause_x3 = True
        # Resume x3 buys when recovery conditions are detected
        elif price > ma200 and (dd - self.min_dd_seen) >= 0.10 and self.has_higher_low(prices, t):
            self.min_dd_seen = 0.0  # Reset min_dd_seen as a recovery is considered
            self.pause_x3 = False

    def get_amounts_to_buy(self, dd):
        # Get the percentage of total capital that should be invested in each type of asset for current drawdown
        buy_amounts = {}
        for pct, (buy_pct, buy_type) in self.entry_thresholds.items():
            if pct > dd:
                if buy_type == "x3" and self.pause_x3:
                    continue
                max_eur = self.max_pcts[buy_type] * self.initial_capital
                buy_amounts[buy_type] = min(max(buy_amounts.get(buy_type, 0), buy_pct * self.initial_capital), max_eur)
            else:
                # Thresholds are sorted in descending order, so deeper thresholds are not reached either
                break

        return buy_amounts

    def get_buys_to_sell(self, asset, t):
        return asset.check_buys_yields(t)

    def execute_sells(self, wallet, asset, lev_factor, buys_ready, t, current_dd, current_day):
        sells_counter = 0
        for i, buy in buys_ready.items():
            # Update index taking into account previous sells
            updated_idx = i - sells_counter

            # Sell the buy that has reached its yield target (by index)
            amount, fees = asset.sell_by_index(updated_idx, t)  # Sell shares from current lev factor
            wallet.pay_fees(fees)

            # Update the counter of performed sells
            sells_counter += 1

            # Look if the amount retrieved can be rotated to previous leverage factors
            prev_factor = self.get_prev_factor(lev_factor)

            # If there is a previous leverage factor and asset rotation is activated
            if prev_factor != lev_factor and self.rotate:
                prev_asset = wallet.get_asset(prev_factor)
                success, fees, amount_bought = prev_asset.rotate_buy(asset.get_ticker(), amount, t, current_dd)
                if success:
                    wallet.receive(amount - amount_bought)  # Leftover from rounding to whole shares goes to cash
                    wallet.pay_fees(fees)
                    wallet.track_rotate(f"{lev_factor} to {prev_factor}", current_day)
                else:
                    wallet.receive(amount)
                    wallet.track_sell(lev_factor, current_day)

            # Otherwise, sell asset and accumulate cash or not leveraged ETF shares (x1)
            else:
                # Save cash until the initial capital is recovered
                new_cash = min(amount, max(self.initial_capital - wallet.cash, 0.0))
                earnings = amount - new_cash
                wallet.receive(new_cash)
                wallet.track_sell(lev_factor, current_day)
                # The remaining amount is considered as "earnings" and will be invested in x1 ETF if possible
                if earnings > 0.0:
                    prev_asset = wallet.get_asset("x1_save")
                    # x1_save allows fractional shares, so the whole amount is always bought on success
                    success, fees, _ = prev_asset.rotate_buy(asset.get_ticker(), earnings, t, current_dd)
                    if success:
                        wallet.track_buy(f"x1_save", current_day)
                        wallet.pay_fees(fees)
                    else:
                        wallet.receive(earnings)  # If the buy does not succeed put also in cash

    def buy_or_rotate(self, wallet, t, current_dd, current_day):
        target_investment_by_asset = self.get_amounts_to_buy(current_dd)
        for lev_factor, target_amount in target_investment_by_asset.items():
            asset = wallet.get_asset(lev_factor)
            invested_amount = asset.get_invested_eur()
            if target_amount > invested_amount:
                amount_to_invest = target_amount - invested_amount

                # FIRST, TRY TO ROTATE
                prev_factor = self.get_prev_factor(lev_factor)
                if prev_factor != lev_factor and self.rotate:
                    prev_asset = wallet.get_asset(prev_factor)
                    extra_cash = 0.0 if not prev_asset else prev_asset.get_extra_cash(t)
                    # Only rotate if the target asset can be bought (e.g., it has not been knocked out)
                    if extra_cash > 0.0 and asset.get_price(t) > 0.0:
                        amount_to_rotate = min(amount_to_invest, extra_cash)
                        amount_rotated, sell_fees = prev_asset.sell_amount(amount_to_rotate, t, asset.get_ticker())
                        if amount_rotated > 0.0:
                            success, buy_fees, amount_bought = asset.rotate_buy(prev_asset.get_ticker(), amount_rotated, t, current_dd)
                            # Sold amount that could not be bought (failed buy or rounding to whole shares) goes to cash
                            wallet.receive(amount_rotated - amount_bought)
                            amount_to_invest -= amount_bought
                            if success:
                                wallet.track_rotate(f"{prev_factor} to {lev_factor}", current_day)
                            else:
                                wallet.track_sell(prev_factor, current_day)
                            wallet.pay_fees(sell_fees + buy_fees)

                # BUY WITH CASH
                amount_to_invest = min(amount_to_invest, wallet.cash)
                if amount_to_invest > 0.0:
                    success, fees, amount_bought = asset.cash_buy(amount_to_invest, t, current_dd)
                    if success:
                        wallet.spend(amount_bought)
                        wallet.pay_fees(fees)
                        wallet.track_buy(lev_factor, current_day)

    def sell_or_rotate(self, wallet, t, current_dd, current_day):
        for lev_factor in self.assets:
            # Get asset from wallet
            asset = wallet.get_asset(lev_factor)
            if not asset.get_buys():
                continue

            # Check if the criteria to sell is matched
            buys_ready = self.get_buys_to_sell(asset, t)

            # Execute sells
            self.execute_sells(wallet, asset, lev_factor, buys_ready, t, current_dd, current_day)

    def compute_debt_costs(self, wallet, t, gap_days):
        # Debt and time under water are accounted in calendar days (gap_days = days until the next data row),
        # the same unit used by CAGR and the baseline scenario
        owed_money = self.initial_capital - wallet.cash
        if owed_money > 0.0:
            wallet.track_debt_time(gap_days)  # +gap_days with debt
            if self.debt_yield > 0.0:
                # In the mortgage agreement they use 360 to compute interest costs
                daily_debt_cost = owed_money * self.debt_yield / 360
                wallet.track_debt_cost(daily_debt_cost * gap_days)

        # Value assets at current price (t), not at the last price of the period
        if wallet.get_total_value(t) < self.initial_capital:
            wallet.track_time_under_water(gap_days)  # +gap_days under water

    def backtest(self):
        # Clean log file from previous backtests
        if self.log_path is not None and os.path.exists(self.log_path):
            os.remove(self.log_path)

        # Convert time series DataFrames into numpy arrays (more efficient)
        days = self.input_dfs["x1"]['Days'].to_numpy(dtype=np.int64)
        # Returns prices, ath, dd, dmax
        prices, _, dd, _ = self.compute_drawdowns(self.input_dfs["x1"])
        # Leveraged assets only need their prices (drawdowns are always computed over x1)
        prices_dict = {asset: self.input_dfs[asset]['Adj Close'].to_numpy(dtype=np.float64) for asset in self.assets}
        # MA200 of x1 is computed once for the whole period (only used by risk control)
        ma200 = self.compute_moving_average(prices, 200) if self.risk_control else None

        # Initialise wallet
        wallet = Wallet(self.initial_capital)
        # "x1_save" allows fractional because it will be a fund, not an ETF
        wallet.add_asset("x1_save", Asset("S&P500 x1", prices, -1,  "none", -1, self.log_path, **self.trading_costs))
        for asset in self.assets:
            wallet.add_asset(asset, Asset(f"S&P500 {asset}", prices_dict[asset], self.initial_capital * self.max_pcts[asset],
                                          self.yield_targets[asset], self.yield_values[asset], self.log_path, self.allow_fractional,
                                          **self.trading_costs))

        # Simulate the strategy day by day along the whole dataset
        n = len(prices)
        for t in range(n):
            current_dd, current_day = dd[t], days[t]

            # Update x3 pause logic (only needs x1 prices)
            if self.risk_control:
                self.update_x3_pause_state(current_dd, prices, ma200[t], t)

            # Buy or rotate
            self.buy_or_rotate(wallet, t, current_dd, current_day)

            # Sell or rotate
            self.sell_or_rotate(wallet, t, current_dd, current_day)

            # Add debt financial costs (daily interest rate) for the calendar days until the next data row (weekends included)
            gap_days = int(days[t + 1] - days[t]) if t + 1 < n else 0
            self.compute_debt_costs(wallet, t, gap_days)

        return wallet.to_dict()
