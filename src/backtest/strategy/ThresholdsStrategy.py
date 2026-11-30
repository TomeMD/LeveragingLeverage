import os
import streamlit as st
import numpy as np

from src.paths import LOGS_DIR
from src.backtest.strategy.Strategy import Strategy
from src.backtest.strategy.Asset import Asset
from src.backtest.strategy.Wallet import Wallet


class ThresholdsStrategy(Strategy):

    def __init__(self, initial_capital, entry_thresholds, input_dfs, rotate, risk_control, yield_targets, yield_values, debt_yield, allow_fractional=True):
        super().__init__("Thresholds", initial_capital, input_dfs)
        # Sort thresholds from the smallest to the biggest drawdown
        self.entry_thresholds = dict(sorted(entry_thresholds.items(), reverse=True))
        self.rotate = rotate
        self.assets = sorted({asset for _, asset in entry_thresholds.values()})
        self.yield_targets = yield_targets
        self.yield_values = yield_values
        self.debt_yield = debt_yield
        self.max_pcts = {}
        self.market_state = "NORMAL"
        self.risk_control = risk_control
        self.change_counter = 0
        self.pause_x3 = False
        self.min_dd_seen = 0.0
        self.allow_fractional = allow_fractional

        # Maximum percentage of initial capital that can be invested in each asset
        for buy_pct, buy_type in self.entry_thresholds.values():
            self.max_pcts[buy_type] = max(self.max_pcts.get(buy_type, 0.0), buy_pct)

        # Initialise logs directory
        LOGS_DIR.mkdir(exist_ok=True)
        self.log_path = LOGS_DIR / "thresholds.log"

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

    def update_market_state(self, dd, prices, t):
        # Crisis is about to start
        if self.market_state == "NORMAL" and dd <= -0.10:
            self.market_state = "CRISIS"
            self.min_dd_seen = dd

        # Inside crisis
        elif self.market_state in ("CRISIS", "RECOVERY"):
            self.min_dd_seen = min(self.min_dd_seen, dd)

        # Recovering from crisis
        if self.market_state == "CRISIS" and self.has_higher_low(prices, t):
            self.market_state = "RECOVERY"

        # Come back to normal state
        if self.market_state == "RECOVERY" and dd > -0.15:
            self.market_state = "NORMAL"
            self.min_dd_seen = 0.0

    def update_x3_pause_state(self, dd, prices, t):
        #self.update_market_state(dd, prices, t)
        self.min_dd_seen = min(self.min_dd_seen, dd)
        price = prices[t]
        ma200 = prices[max(0, t-200):t+1].mean()

        pause_condition = (dd <= -0.35 and price < ma200 and not self.has_higher_low(prices, t))

        resume_condition = (price > ma200 and (dd - self.min_dd_seen) >= 0.10 and self.has_higher_low(prices, t))

        if not self.pause_x3 and pause_condition:
            self.change_counter += 1
            self.pause_x3 = True

        if self.pause_x3 and resume_condition:
            self.change_counter += 1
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

    def execute_sells(self, wallet, asset, lev_factor, buys_ready, t, current_dd, current_day, interactive):
        sells_counter = 0
        for i, buy in buys_ready.items():
            if interactive:
                print(f"SELL IN PROCESS @amount {buy['amount']}")
                _ = input("Enter to see result: ")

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
            if prev_factor in self.assets and prev_factor != lev_factor and self.rotate:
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

    def buy_or_rotate(self, wallet, t, current_dd, current_day, interactive=False):
        target_investment_by_asset = self.get_amounts_to_buy(current_dd)
        for lev_factor, target_amount in target_investment_by_asset.items():
            asset = wallet.get_asset(lev_factor)
            invested_amount = asset.get_invested_eur()
            if target_amount > invested_amount:
                amount_to_invest = target_amount - invested_amount
                if interactive:
                    print(f"BUY IN PROCESS @amount {amount_to_invest}")
                    _ = input("Enter to see result: ")

                # FIRST, TRY TO ROTATE
                prev_factor = self.get_prev_factor(lev_factor)
                if prev_factor in self.assets and prev_factor != lev_factor and self.rotate:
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

    def sell_or_rotate(self, wallet, t, current_dd, current_day, interactive=False):
        for lev_factor in self.assets:
            # Get asset from wallet
            asset = wallet.get_asset(lev_factor)

            # Check if the criteria to sell is matched
            buys_ready = self.get_buys_to_sell(asset, t)

            # Execute sells
            self.execute_sells(wallet, asset, lev_factor, buys_ready, t, current_dd, current_day, interactive)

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

    def backtest(self, interactive=False):
        # Clean log file from previous backtests
        if os.path.exists(self.log_path):
            os.remove(self.log_path)

        # Convert time series DataFrames into numpy arrays (more efficient)
        days = self.input_dfs["x1"]['Days'].to_numpy(dtype=np.int64)
        prices, ath, dd, dmax = self.compute_drawdowns(self.input_dfs["x1"])
        prices_dict, ath_dict, dd_dict, dmax_dict = {}, {}, {}, {}
        for asset in self.assets:
            prices_dict[asset], ath_dict[asset], dd_dict[asset], dmax_dict[asset] = self.compute_drawdowns(self.input_dfs[asset])

        # Initialise wallet
        wallet = Wallet(self.initial_capital)
        # "x1_save" allows fractional because it will be a fund, not an ETF
        wallet.add_asset("x1_save", Asset("S&P500 x1", prices, -1,  "none", -1, self.log_path))
        for asset in self.assets:
            wallet.add_asset(asset, Asset(f"S&P500 {asset}", prices_dict[asset], self.initial_capital * self.max_pcts[asset],
                                          self.yield_targets[asset], self.yield_values[asset], self.log_path, self.allow_fractional))

        # Compute prices, ath, drawdowns and max drawdowns along the whole dataset
        n = len(prices)
        for t in range(n):
            current_dd, current_dmax, current_day = dd[t], dmax[t], days[t]

            if interactive:
                st.info(f"@iteration {t}: @price: {prices[t]} @dd: {current_dd} @dmax: {current_dmax}")
                st.info(f"@iteration {t}: @cash: {wallet.cash}")

            # Update x3 pause logic (only needs x1 prices)
            if self.risk_control:
                self.update_x3_pause_state(current_dd, prices, t)

            # Buy or rotate
            self.buy_or_rotate(wallet, t, current_dd, current_day, interactive)

            # Sell or rotate
            self.sell_or_rotate(wallet, t, current_dd, current_day, interactive)

            # Add debt financial costs (daily interest rate) for the calendar days until the next data row (weekends included)
            gap_days = int(days[t + 1] - days[t]) if t + 1 < n else 0
            self.compute_debt_costs(wallet, t, gap_days)

        return wallet.to_dict()
