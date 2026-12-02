<h1><img src="img/logo.svg" alt="Leveraging Leverage" height="48"></h1>

A compact backtesting framework for medium-term trading strategies, built to evaluate leveraged exposures under severe drawdowns and crisis regimes. The engine explicitly models borrowed capital: borrowing interest is applied daily, so strategies that remain invested longer incur larger financing penalties. This design highlights trade-offs between aggressive leverage and time-at-risk during downturns.

**Live app:** [leveragingleverage.streamlit.app](https://leveragingleverage.streamlit.app) (hosted on Streamlit Community Cloud: if it has been idle, it takes a moment to wake up).



## What this project does

- Builds synthetic leveraged NAVs (x2, x3...) from a base price series such as the S&P 500, with daily compounding, TER and an optional knockout.
- Backtests a threshold-driven strategy: it borrows the initial capital and buys leveraged assets when the index falls below drawdown thresholds, then sells each buy when it reaches its yield target.
- Charges daily interest on the borrowed money that is invested, plus broker fees, so the time at risk has a cost.
- Evaluates more than 2,000 strategy configurations over consecutive historical periods in parallel and ranks them by CAGR, Adjusted CAGR, Time Under Water or a combined score.
- Describes the loaded dataset: drawdowns, volatility, gaps in the data and the features the strategy uses (MA200).
- Every metric or parameter is further described in the Help page, with formulas and examples.



## Quick guide

### Run it locally

You need **Python 3.12 or newer** with support for virtual environments. The launcher scripts create a virtual environment (`my_venv`), install the requirements and start the app in your browser.

Windows:

```bat
.\run_app.bat
```

Linux:

```shell
./run_app.sh
```

Or by hand, from the project folder:

```shell
python3 -m venv my_venv
source my_venv/bin/activate
pip install -r requirements.txt
streamlit run src/streamlit_app.py
```

### First steps

1. **Load data** in the sidebar: download the S&P 500 from Yahoo Finance (the default, daily since 1927) or upload a CSV.
2. **Dashboard:** look at the price, or create a leveraged dataset in the sidebar (e.g. L = 3) to compare it with the index.
3. **Backtest:** keep the default strategy, pick the dates (2000–2010 by default) and press **Run backtest**.
4. **Evaluation:** press **Evaluate strategy** to test all the configurations over all the periods, then look for the configurations that hold up in every period.
5. Hover the **?** icons, or open **Help**, to see the meaning of each metric.



## Data

The sidebar loads the dataset that every page uses.

- **Yahoo Finance:** `sp500` (`^GSPC`, the S&P 500 index) or `nasdaq` (`QQQ`, the Nasdaq-100 ETF, since 1999), daily or monthly, from a start year. The download is also saved as a CSV in `data/`.
- **CSV file:** it needs a `Date` and an `Adj Close` column. Other columns (`Close`, `High`, `Low`, `Open`, `Volume`) are optional, and an unnamed index column (as written by `DataFrame.to_csv`) is ignored. The files saved in `data/` and the CSVs downloaded from the app can be uploaded again.
- **Daily data:** leveraged assets and backtests assume one row per trading day (the TER, the MA200 and the lookbacks of the strategy are counted in rows). The sidebar warns when the dataset does not look daily.
- **Create leveraged dataset:** builds an x`L` version of the index for the Dashboard comparison (the backtests build their own x2 and x3 automatically).
- **Clean cache** forgets the loaded dataset and every result. **Clean data and logs** deletes the files in `data/` and `logs/`.



## Pages

### Dashboard

Price of the loaded index over time, and the comparison between the index and each leveraged dataset created in the sidebar (both rebased to 100), with a CSV download of the leveraged series.

### Backtest: a single run

1. Set the initial capital, the debt yield and the dates.
2. Set the strategy: the entry thresholds table, the yield target of each asset and the switches (rotate, risk control, fractional shares).
3. Press **Run backtest**.

The results show the final value against the base scenario (buy and hold), the fees, the debt cost, the CAGR, the Adjusted CAGR and the TUW, a chart with the index, x2, x3 and every buy and sell, and the amount invested in each asset against its value at the end. If a parameter changes after the run, a warning reminds you to run it again. The run also writes a trace of every operation in `logs/thresholds.log`.

| Parameter | Effect |
|---|---|
| Initial capital | Borrowed capital available to invest (it scales the results). |
| Debt yield (annual) | Interest rate of the borrowed money: higher values penalise staying invested for a long time. |
| Entry thresholds | Drawdown of the index → share of the initial capital to have invested in an asset (x1, x2, x3). |
| Yield target | When each buy is sold: automatic (the gain that recovers the drawdown at buy time), a fixed gain, or never. |
| Rotate | Moves money between leverage factors (e.g. x2 → x3 when buying, x3 → x2 when selling) instead of only cash ↔ asset. |
| Risk control | Pauses new x3 buys in crisis conditions (deep drawdown, below the MA200, no higher low) until the market recovers. |
| Allow fractional shares | If off, only whole shares are bought and the remainder stays in cash. |

### Evaluation: many configurations

1. Choose the length of the periods (5 years by default). The loaded dataset is split into consecutive periods of that length from its first date, and the last period also takes the remaining time.
2. Select the periods you want to test in the table (each one shows how much of it the dataset covers), then click **Evaluate strategy** and wait.
3. Choose the reference metric (Score, CAGR, Adjusted CAGR or TUW) and read the results:
   - the best configuration and its averages over the periods;
   - the global ranking of all the configurations;
   - the best configuration of each period;
   - a robustness heatmap (configurations × periods);
   - the drill-down of any configuration, period by period.

The configurations combine 11 entry threshold templates, the yield target of each asset (auto, none, or a fixed 25%, 50%, 75% or 100%), Rotate and Risk control: 2,028 configurations, defined in `src/evaluation/configs.py`. Each one is backtested in every selected period, in parallel on all the CPU cores, so a full evaluation of the S&P 500 (19 periods of 5 years) runs about 38,500 backtests: some seconds with many cores, a few minutes with one. The results use the Settings of the moment, and a warning appears when the Settings or the selected periods change afterwards.

### Settings

Global parameters of the simulations. Evaluation uses them for every configuration, and Backtest takes the initial capital and the debt yield as defaults (editable in each run). **Restore defaults** brings back these values:

| Setting | Default | Meaning |
|---|---|---|
| Initial capital | 10,000 € | Borrowed capital available to invest. |
| Debt yield (annual) | 3.25% | Interest of the borrowed money, charged daily (rate / 360) while it is invested. |
| TER of leveraged assets (annual) | 0.75% | Total expense ratio of x2, x3..., discounted daily from their value. |
| Trading fee | 0.12% | Broker fee of every buy and sell, as a fraction of the amount. |
| Minimum fee per trade | 1 € | Fees are never lower than this. |
| Minimum trade | 5 € | Buys and sells below this amount are skipped. |
| Minimum period coverage | 90% | Evaluation periods covered below this share are evaluated with a warning. |

### Dataset Info

What the loaded dataset contains, computed without modifying it:

- **Summary:** rows, period, periodicity, rows per year, weekdays without data, the longest gap between two rows, since when High/Low are real (the S&P 500 only repeats the close before 1962) and whether `Adj Close` includes dividends.
- **Statistics:** annualised return and volatility, max and current drawdown, best and worst day, share of positive days, the longest time below a previous maximum, and the 10 deepest drawdowns with their decline, recovery and time underwater.
- **Charts:** drawdown from the maximum, price with its MA200 (as the risk control computes it), 1-year rolling volatility, and the distribution of the daily returns.
- **Data:** the table of the dataset for a range of dates, optionally with the computed features, and its CSV download.

### Help

A searchable glossary of every metric and parameter: Backtest results, strategy parameters, Evaluation metrics, the Settings and the Dataset Info statistics, with formulas and worked examples. The same short texts appear as tooltips (**?**) next to the metrics, table columns and inputs.

### Charts and zoom

The charts with dates (Dashboard, Backtest and Dataset Info) share the same controls:

- **Drag a box** on the chart to zoom in on those dates. In the Dashboard and Backtest charts the series are rebased to 100 at the first date of the zoom, so the gains are read from there.
- The **1M, 6M, 1Y, 5Y** buttons show the last months or years, and **All** the whole period.
- **Log scale:** a logarithmic y axis, where the same percentage change looks the same at any level.

The app follows the light or dark mode of your system (it can be changed in the app menu, ⋮ → Settings).



## Leverage & borrowing modelling

- **Leverage:** the daily returns of the base series are multiplied by the leverage factor L, and the NAV compounds these leveraged returns, so the volatility decay of daily-rebalanced ETPs is reproduced.
- **TER:** applied as a daily multiplicative fee from the annual TER (TER / 252 per trading day).
- **Knockout:** if enabled, a day with a leveraged loss of 100% or more takes the NAV to zero and it stays there (an ETP that ceases to exist). Useful if the leveraged ETPs do not have an ["Air Bag" mechanism](https://leverageshares.com/en-eu/insights/the-air-bag-mechanism/).
- **Borrowing cost:** the initial capital is borrowed, but interest is only charged on the invested part (initial capital − cash), every calendar day at debt yield / 360. It is subtracted from the final value in the CAGR, so longer time invested directly reduces the net return.
- **Savings:** earnings above the initial capital are saved in the index (x1), outside the leveraged trading.
- **Fees:** every buy and sell pays a percentage of the amount, with a minimum per trade. Rotations pay both sides.



## Metrics

The Help page has the formula and an example of each one.

| Metric | Meaning |
|---|---|
| Total value | Cash + market value of the assets at the end (before debt cost and fees). |
| Debt cost | Interest paid for the borrowed money while it was invested. |
| Days with debt | Calendar days with part of the borrowed capital invested. |
| Fees | Total broker fees of all the buys and sells. |
| Base scenario | Buy and hold: the value of investing all the initial capital in the index on the first day. |
| CAGR | Compound annual growth rate of the net value (total value − debt cost − fees) over the whole period. |
| Adjusted CAGR | Like the CAGR, but annualised over the days with debt only: the return while the money was invested. |
| Time Under Water (TUW) | Share of the calendar days in which the wallet was worth less than the initial capital. Lower is better. |
| Base CAGR | CAGR of the base scenario, after its debt cost (all the capital, all the period) and its buy fee. |
| Score (Evaluation) | 2 × CAGR − 0.5 × TUW, each normalised between 0 and 1 against all the results of the evaluation. |
| Worst period score (Evaluation) | Lowest score of a configuration among the periods: how it does in its worst one. |
| Excess CAGR (Evaluation) | CAGR − Base CAGR: how much the strategy beats buying and holding. |



## Project structure

```
├── run_app.sh / run_app.bat   Launchers: virtual environment, requirements and app
├── requirements.txt
├── .streamlit/config.toml     Theme (primary colour of the logo, light and dark)
├── img/                       Logo
├── data/                      Datasets downloaded from Yahoo Finance (not in git)
├── logs/                      Trace of the last backtest (not in git)
└── src/
    ├── streamlit_app.py       Entry point: page setup, navigation and sidebar
    ├── paths.py               Project folders
    ├── visualization.py       Plotly charts and log-scale ticks
    ├── sidebar/               Data source (CSV / Yahoo Finance) and leveraged datasets
    ├── dashboard/             Dashboard page
    ├── backtest/              Backtest page, metrics and its chart
    │   └── strategy/          Engine: Strategy, ThresholdsStrategy, Wallet, Asset and the strategy builders
    ├── evaluation/            Evaluation page, configurations and periods, parallel batch evaluation
    ├── settings/              Global parameters (config.py) and the Settings page
    ├── dataset_info/          Dataset Info page
    ├── datasets/              Pure data functions: dates, leverage, statistics and features
    ├── glossary/              Terms (tooltips) and the Help page
    └── utils/                 Session state and chart zoom helpers
```



## Notes for developers

- **Restart the app after editing the code, before using Evaluation.** The parallel evaluation runs in worker processes that keep the code loaded when they started, so after an edit they can fail (`BrokenProcessPool`) until the app is restarted. It does not happen when the code does not change.
- **Adding a strategy:** subclass `Strategy` in `src/backtest/strategy/`, register it in `STRATEGY_BUILDERS` (`builders.py`) and give it a configuration space for Evaluation (today `configs.py` only generates configurations of the threshold strategy).
- **Adding a setting:** add a field to `Settings` in `src/settings/config.py`, with its default, section, label and help. The Settings page and the Help page show it automatically.
- Keep experiments comparable: fix the initial capital, the debt yield, the TER and the periods when comparing strategies.



## Current limitations

- **Dividends are not included** with `^GSPC`: it is a price index (`Adj Close` = `Close`), while an accumulating ETF reinvests them, so the returns of the index and of the backtests are lower than real.
- Leveraged assets are **synthetic**: they model the daily leverage and the TER, not the financing cost of real ETPs, their tracking error or their spreads.
- Trades execute at the **close** of the day of the signal, without slippage, and without taxes.
- Leveraged assets and backtests assume **daily** data.



## Roadmap

- More detail on each operation: hover and click a buy or sell on the chart to see why it was made.
- More realism, each parameter optional and off by default: unfavourable prices (slippage), execution on the next day, dividends and financing cost of the leveraged ETPs, and taxes. Real-world ETPs will be incorporated, although their main limitation is their shorter historical data availability.
- Evaluation of several strategies, and new strategies (trend following, rebalancing, volatility targeting...).
- An architecture document and docstrings for the engine.



## License

Free to use, copy and modify for **non-commercial purposes only**. See [LICENSE](LICENSE) for the terms.
