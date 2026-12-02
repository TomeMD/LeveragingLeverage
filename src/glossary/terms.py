from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    """A metric or parameter of the app: its tooltip (help=) and its entry in the Help page."""
    name: str
    short: str  # Tooltip next to a metric, a table column or an input
    definition: str = ""  # Longer explanation for the Help page (the short text is shown if empty)
    formula: str = ""  # LaTeX
    example: str = ""


# Results of a backtest (Backtest page, and per period in Evaluation). Keys are the column names of the results
RESULTS = {
    "gross_value": Term(
        "Total value",
        "Cash plus the market value of the assets at the end of the period, before debt cost and fees.",
        "What the wallet is worth at the end: the money not invested plus what the assets are worth at the last price. "
        "Debt cost and fees are not subtracted here (they are subtracted in the CAGR).",
        r"\text{Total value} = \text{Cash} + \text{Assets value}",
        "5,000 € in cash and assets worth 7,500 € give a total value of 12,500 €."),
    "cash": Term(
        "Cash",
        "Money not invested at the end of the period.",
        "The strategy borrows the initial capital and only invests part of it, when the index falls. Cash is what is "
        "left without investing at the end, including the money recovered with the sales."),
    "assets_value": Term(
        "Assets value",
        "Market value at the end of the period of all the assets held (x1, x2, x3 and the savings in x1).",
        "Quantity of each asset multiplied by its last price, added up. It includes `x1_save`: the earnings above the "
        "initial capital, which are saved in the index (x1)."),
    "fees": Term(
        "Fees",
        "Total broker fees paid for all the buys and sells.",
        "Each buy or sell pays a percentage of its amount, but never less than the minimum fee (both in Settings). "
        "Rotations pay the fee of the sell and of the buy.",
        r"\text{Fee} = \max(\text{amount} \times \text{fee \%},\ \text{minimum fee})",
        "With the defaults (0.12%, minimum 1 €), a 2,000 € buy pays 2.40 € and a 500 € buy pays 1 €."),
    "debt_cost": Term(
        "Debt cost",
        "Interest paid for the borrowed money while it is invested (debt yield / 360 per calendar day).",
        "The initial capital is borrowed, but interest is only paid for the part that is invested (initial capital "
        "minus cash), every calendar day, weekends included. The days with debt are shown next to it.",
        r"\text{Debt cost} = \sum_{\text{days}} (\text{Initial capital} - \text{Cash}) \times \frac{\text{Debt yield}}{360}",
        "4,000 € invested for 30 days at 3.25% cost 4,000 × 0.0325 / 360 × 30 = 10.83 €."),
    "debt_time": Term(
        "Days with debt",
        "Calendar days with part of the borrowed capital invested.",
        "Days in which some of the borrowed money was invested, so it was paying interest. The Adjusted CAGR uses them."),
    "base_scenario": Term(
        "Base scenario",
        "Buy and hold: the value at the end of investing all the initial capital in the index (x1) on the first day.",
        "The reference to beat: borrow the initial capital, buy the index on the first day and keep it until the end. "
        "It pays interest for the whole capital during the whole period (shown next to it) and one buy fee.",
        r"\text{Base scenario} = \text{Initial capital} \times \frac{P_{\text{end}}}{P_{\text{start}}}",
        "10,000 € and an index that goes from 1,000 to 1,500 points give 15,000 €."),
    "cagr": Term(
        "CAGR",
        "Compound annual growth rate of the net value (after debt cost and fees) over the whole period.",
        "The constant yearly return that turns the initial capital into the net value at the end. The net value is the "
        "total value minus the debt cost and the fees. All the calendar days of the period count.",
        r"\text{CAGR} = \left(\frac{\text{Total value} - \text{Debt cost} - \text{Fees}}{\text{Initial capital}}\right)^{365 / \text{days}} - 1",
        "A net value of 12,100 € from 10,000 € in 2 years (730 days): (12,100 / 10,000)^(365/730) − 1 = 10%."),
    "adjusted_cagr": Term(
        "Adjusted CAGR",
        "Like the CAGR, but over the days with debt only: the yearly return of the time the money was really invested.",
        "The same net value as the CAGR, but annualised over the days with debt instead of the whole period. It shows "
        "the return of the money while it was invested. If there was never debt (no buys), it is the CAGR.",
        r"\text{Adjusted CAGR} = \left(\frac{\text{Net value}}{\text{Initial capital}}\right)^{365 / \text{days with debt}} - 1",
        "The same 12,100 € as in the CAGR, but with debt during 365 days only: (12,100 / 10,000)^(365/365) − 1 = 21%."),
    "tuw": Term(
        "Time Under Water (TUW)",
        "Share of the calendar days in which the wallet was worth less than the initial capital. Lower is better.",
        "Out of all the calendar days of the period, the share in which the total value was below the initial capital "
        "(the borrowed money). It measures how long the strategy was losing.",
        r"\text{TUW} = \frac{\text{days with Total value} < \text{Initial capital}}{\text{days in the period}}",
        "Below the initial capital on 150 of 1,000 days: TUW = 15%."),
    "base_cagr": Term(
        "Base CAGR",
        "CAGR of the base scenario, after its debt cost and its buy fee.",
        "The CAGR of buying and holding the index with all the borrowed capital, after its interest and fee.",
        r"\text{Base CAGR} = \left(\frac{\text{Base scenario} - \text{Base debt cost} - \text{fee}}{\text{Initial capital}}\right)^{365 / \text{days}} - 1",
        "A base net value of 9,000 € from 10,000 € in 1 year: Base CAGR = −10%."),
    "base_debt_cost": Term(
        "Base debt cost",
        "Interest of the base scenario: all the initial capital during all the period.",
        formula=r"\text{Initial capital} \times \text{days} \times \frac{\text{Debt yield}}{360}"),
    "base_debt_time": Term(
        "Base days with debt",
        "Calendar days of the period: the base scenario is in debt from the first day to the last."),
}

# Metrics that only exist in the Evaluation page (many configurations over many periods)
EVALUATION = {
    "score": Term(
        "Score",
        "Weighted sum of the normalised metrics (higher CAGR and lower TUW give a higher score).",
        "Each result (one configuration in one period) gets a score from its metrics, normalised between 0 and 1 "
        "against all the results of the evaluation (min-max). The weights favour the CAGR and penalise the TUW."),
    "worst_score": Term(
        "Worst period score",
        "Lowest score of the configuration among the evaluated periods: how it does in its worst period.",
        "A robust configuration keeps a good score in all the periods, not only on average."),
    "excess_cagr": Term(
        "Excess CAGR",
        "CAGR minus the base CAGR: how much the strategy beats buying and holding the index.",
        formula=r"\text{Excess CAGR} = \text{CAGR} - \text{Base CAGR}",
        example="A CAGR of 5.66% and a base CAGR of −6.10% give an excess CAGR of 11.76 points."),
    "value_vs_base": Term(
        "Value vs base",
        "Total value divided by the base scenario (above 1, the strategy ends with more money).",
        formula=r"\frac{\text{Total value}}{\text{Base scenario}}",
        example="19,314 € against a base scenario of 8,642 € gives 2.23."),
    "period": Term(
        "Period",
        "Historical window in which every configuration is backtested.",
        "The loaded dataset is split into consecutive periods of the chosen length (5 years by default) from its "
        "first date. The last period also takes the remaining time when it is shorter than that length."),
    "coverage": Term(
        "Coverage",
        "Share of the period covered by the loaded dataset, from its first to its last date in the period.",
        "Periods without data in the loaded dataset are not evaluated. Periods covered below the minimum coverage of "
        "Settings are evaluated anyway, with a warning, because their results cover a shorter time."),
    "config": Term(
        "Configuration",
        "Entry thresholds (T), yield targets (Y), and whether Rotate (ROT) and Risk control (RC) are on.",
        "Each configuration combines an entry thresholds template T[...], the yield target of each asset Y[...] "
        "(auto, none or numXX for a XX% target) and the switches ROT and RC when they are on."),
}

# Parameters of the threshold-based strategy (Backtest page)
STRATEGY = {
    "entry_thresholds": Term(
        "Entry thresholds",
        "Drawdown of the index → % of the initial capital to have invested in an asset.",
        "Each row says: when the index (x1) falls this much from its maximum, have this share of the initial capital "
        "invested in this asset. Percentages are totals per asset, not additional buys: the deepest drawdown reached "
        "sets the amount.",
        example="-0.30 → 0.30 → x2: when the index is 30% below its maximum, invest up to 30% of the capital in x2."),
    "yield_target": Term(
        "Yield target",
        "When each buy of an asset is sold: automatic (recover the drawdown), a fixed gain, or never.",
        "Every buy is sold when its price has risen above its target. Automatic: the gain that recovers the drawdown "
        "of the index when it was bought. Numerical value: a fixed gain (0.5 = +50%). None: never sell (accumulate).",
        r"\text{Automatic target} = \frac{1}{1 + \text{drawdown at buy time}} - 1",
        "Bought when the index was at −20%: 1 / (1 − 0.20) − 1 = 25%, so it is sold after a +25% gain."),
    "rotate": Term(
        "Rotate between leverage factors",
        "Move money between leverage factors (e.g. x2 ↔ x3) instead of only buying with cash and selling to cash.",
        "When a buy of a higher factor is due, it first uses the extra value of the previous factor of the "
        "configuration (above its maximum). When a buy reaches its yield target, the money goes to the previous factor "
        "instead of to cash. If the rotation cannot be done, it is an ordinary sell."),
    "risk_control": Term(
        "Risk control",
        "Pause new x3 buys in crisis conditions and resume them when the market recovers.",
        "Pauses x3 buys when the index is 35% or more below its maximum, below its 200-day moving average (MA200) and "
        "without a higher low in the last 120 days. Resumes them when it is above the MA200, has recovered 10 points "
        "from the worst drawdown seen, and makes a higher low."),
    "allow_fractional": Term(
        "Allow fractional shares",
        "Buy fractions of a share. If off, only whole shares are bought and the rest stays in cash.",
        "Some brokers only sell whole shares of an ETF. Without fractions, each buy is rounded down to whole shares "
        "and the remainder stays in cash. The savings in x1 always allow fractions (it is a fund)."),
}

# Statistics and features of the loaded dataset (Dataset Info page)
DATASET = {
    "periodicity": Term(
        "Periodicity",
        "Usual spacing between rows, from the median number of days between consecutive dates.",
        "Daily data has one row per trading day. Leveraged assets and backtests assume daily data: their TER, the MA200 "
        "and the lookbacks of the strategy are counted in rows."),
    "missing_weekdays": Term(
        "Weekdays without data",
        "Monday to Friday dates between the first and the last date without a row (holidays included).",
        "Markets close on holidays, about 9 weekdays a year in the US, so most of these are not missing data. Many more "
        "than that, or a long gap, can mean that rows are missing. Only computed for daily data."),
    "longest_gap": Term(
        "Longest gap",
        "Most calendar days between two consecutive rows, with those two dates.",
        "A normal weekend is 3 days. Longer gaps are closures (e.g. the US bank holiday of March 1933, or September "
        "2001) or missing data."),
    "real_high_low": Term(
        "Real High/Low since",
        "First date in which High and Low differ: before it, the dataset repeats the close as High and Low.",
        "Old index data only has the close of each day. In the S&P 500 of Yahoo Finance, High and Low are real from "
        "1962. Anything that uses the range of the day (High/Low) is only realistic from this date."),
    "dividends": Term(
        "Dividends included",
        "Whether Adj Close includes the dividends. No when it equals Close in every row: a price index.",
        "A price index such as ^GSPC does not reinvest the dividends, so its returns (and the backtests on it) are lower "
        "than those of an accumulating ETF. Yes when Adj Close differs from Close: Yahoo Finance adjusts it for the "
        "dividends and splits (e.g. QQQ)."),
    "annual_return": Term(
        "Annualised return",
        "Constant yearly return that turns the first price into the last one (price only, without dividends or costs).",
        "The CAGR of the index itself over the whole dataset. Below it, the growth multiple of the whole dataset.",
        r"\text{Annualised return} = \left(\frac{P_{\text{last}}}{P_{\text{first}}}\right)^{365 / \text{days}} - 1",
        "From 100 to 400 points in 20 years (7,305 days): 4^(365/7,305) − 1 = 7.17%."),
    "volatility": Term(
        "Volatility",
        "Standard deviation of the daily returns, annualised: how much the price usually moves in a year.",
        "The daily returns are scaled to a year with the square root of the rows per year (about 252 trading days). The "
        "rolling volatility chart computes it over the last year of each date.",
        r"\sigma_{\text{annual}} = \sigma_{\text{daily}} \times \sqrt{\text{rows per year}}",
        "A daily standard deviation of 1.2% gives 1.2% × √252 = 19% a year."),
    "drawdown": Term(
        "Drawdown",
        "How far the price is below its highest price until that date (0% at a new maximum).",
        "The strategy buys on drawdowns: its entry thresholds are drawdowns of the index. The max drawdown is the deepest "
        "one of the dataset, and the current drawdown the one of the last date.",
        r"\text{Drawdown}_t = \frac{P_t}{\max_{s \le t} P_s} - 1",
        "A maximum of 5,000 points and a price of 4,000: 4,000 / 5,000 − 1 = −20%."),
    "drawdown_episode": Term(
        "Deepest drawdowns",
        "The worst falls of the dataset: from a maximum (peak) to the lowest price (trough) until the price is back at that maximum (recovery).",
        "Decline: time from the peak to the trough. Recovery: from the trough back to the peak price (\"Not yet\" if it "
        "has not recovered). Underwater: from the peak to the recovery, or to the last date if it has not recovered.",
        example="S&P 500, 1929: peak on 1929-09-16, trough on 1932-06-01 (−86%), back at the peak on 1954-09-22."),
    "longest_underwater": Term(
        "Longest underwater",
        "Longest time below a previous maximum: from that maximum to the first date back at it (or to today).",
        "How long a buy and hold of the index at its worst moment took to break even, without dividends. It is not "
        "always the deepest drawdown: a shallower fall can take longer to recover.",
        example="S&P 500: from the maximum of 1929-09-16 until 1954-09-22, 25 years."),
    "best_worst": Term(
        "Best and worst day",
        "Highest and lowest return of a single row (day) against the previous one, with its date."),
    "positive_share": Term(
        "Positive days",
        "Share of the rows (days) in which the price went up."),
    "rows_per_year": Term(
        "Rows per year",
        "Rows of the dataset divided by its years: about 252 trading days with daily data. Used to annualise the volatility."),
    "ma200": Term(
        "MA200",
        "Mean of the last 200 prices (rows), as the risk control of the strategy computes it.",
        "The 200-day moving average. In the first 199 rows it is the mean of all the prices until then. The risk control "
        "pauses x3 buys when the index is below it, among other conditions."),
}

TERMS = {**RESULTS, **EVALUATION, **STRATEGY, **DATASET}


def tip(key):
    # Tooltip for a metric or a results column; "avg_" and "max_" columns are aggregates over the evaluated periods
    for prefix, text in (("avg_", "Average over the evaluated periods. "), ("max_", "Maximum over the evaluated periods. ")):
        if key.startswith(prefix) and key[len(prefix):] in TERMS:
            return text + TERMS[key[len(prefix):]].short
    return TERMS[key].short if key in TERMS else None
