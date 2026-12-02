import time
import pandas as pd
import streamlit as st
from src.evaluation.batch_evaluation import evaluate_all_configurations, get_periods_coverage
from src.backtest.strategy.builders import STRATEGY_BUILDERS
from src.evaluation.configs import build_all_configurations, PERIODS
from src.datasets.dates import get_date_bounds
from src.settings.config import section_values
from src.utils.utils import _get_settings
from src.glossary.terms import tip

# Rows shown in the heatmap: the browser processes every coloured cell again whenever the table width changes (e.g. when
# folding the sidebar), and all the configurations (2028 x 19 periods) made the page lag
HEATMAP_ROWS = [50, 100, 250, 500]

# Settings sections that change the results (the minimum coverage only changes the warnings)
RESULT_SECTIONS = ("capital", "costs")

# Names of the metrics that can be chosen as reference
REF_METRICS = {"score": "Score", "cagr": "CAGR", "adjusted_cagr": "Adjusted CAGR", "tuw": "TUW"}

SCORE_FORMULA = [
    {"weight": 2.0, "metric": "cagr"},
    {"weight": -0.5, "metric": "tuw"},
]


def asc_is_better(metric):
    if metric == "tuw":
        return True
    return False


def flatten_results(results):
    dfs = []
    for config_name, df in results.items():
        df = df.copy()
        df["config"] = config_name
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)


def compute_score(df, formula, normalizer):
    score = 0.0
    for term in formula:
        score += term["weight"] * normalizer(df[term["metric"]])

    return score


def formula_str(formula, normalizer_name="min-max normalized"):
    terms = []

    for term in formula:
        w = term["weight"]
        metric = term["metric"].replace("_", " ").upper()

        sign = "" if w > 0 else "−"
        abs_w = abs(w)

        terms.append(f"- {sign} {abs_w:g} × {metric}")

    body = "\n".join(terms)

    return (
        f"Score is computed as a weighted sum of {normalizer_name} metrics:\n\n"
        f"{body}\n\n"
        f"Higher score = better overall strategy performance."
    )


def augment_metrics(df):
    df = df.copy()

    df["excess_cagr"] = df["cagr"] - df["base_cagr"]
    df["value_vs_base"] = df["gross_value"] / df["base_scenario"]

    def minmax(s):
        return (s - s.min()) / (s.max() - s.min() + 1e-9)

    df["score"] = compute_score(df, SCORE_FORMULA, minmax)

    return df


def _column_helps(columns, index=None):
    # Tooltips of the result columns (and of the index column) from the glossary
    helps = {c: st.column_config.Column(help=tip(c)) for c in columns if tip(c)}
    if index and tip(index):
        helps["_index"] = st.column_config.Column(help=tip(index))
    return helps


def show_global_kpis(ref_metric, df):
    best_config = df.groupby("config")[ref_metric].mean().sort_values(ascending=asc_is_better(ref_metric)).index[0]

    best_df = df[df["config"] == best_config]

    # The name of the best configuration is too long for a metric: it goes in its own line, its metrics below
    st.markdown(f"**:material/emoji_events: Best configuration** by {REF_METRICS[ref_metric]}: `{best_config}`",
                help=tip("config"))
    c1, c2, c3 = st.columns(3)
    c1.metric("Avg CAGR", f"{best_df['cagr'].mean():.2%}", help=tip("avg_cagr"), border=True)
    c2.metric("Avg Adjusted CAGR", f"{best_df['adjusted_cagr'].mean():.2%}", help=tip("avg_adjusted_cagr"), border=True)
    c3.metric("Avg TUW", f"{best_df['tuw'].mean():.2%}", help=tip("avg_tuw"), border=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Avg score", f"{best_df['score'].mean():.2f}", help=formula_str(SCORE_FORMULA), border=True)
    c2.metric("Worst period score", f"{best_df['score'].min():.2f}", help=tip("worst_score"), border=True)
    c3.metric("Avg debt cost", f"{best_df['debt_cost'].mean():,.0f} €", help=tip("avg_debt_cost"), border=True)


def show_global_ranking(ref_metric, df):
    ranking = (
        df.groupby("config")
        .agg(
            avg_score=("score", "mean"),
            avg_cagr=("cagr", "mean"),
            avg_adjusted_cagr=("adjusted_cagr", "mean"),
            avg_tuw=("tuw", "mean"),
            avg_excess_cagr=("excess_cagr", "mean"),
            worst_score=("score", "min"),
            max_debt_cost=("debt_cost", "max"),
        )
        .sort_values(f"avg_{ref_metric}", ascending=asc_is_better(ref_metric))
        .round(3)
    )

    st.subheader(":material/emoji_events: Global configuration ranking")
    st.dataframe(
        ranking.style
        .background_gradient(subset=["avg_score"], cmap="RdYlGn")
        .background_gradient(subset=["worst_score"], cmap="RdYlGn"),
        width='stretch',
        column_config=_column_helps(ranking.columns, index="config"),
    )


def show_best_by_period(ref_metric, df):
    best = df.sort_values(ref_metric, ascending=asc_is_better(ref_metric)).groupby("period").first().reset_index()

    st.subheader(":material/calendar_month: Best configuration per period")
    st.dataframe(
        best[[
            "period",
            "config",
            "cagr",
            "tuw",
            "debt_cost",
            "debt_time",
            "score"
        ]].round(3),
        width='stretch',
        column_config=_column_helps(["period", "config", "cagr", "tuw", "debt_cost", "debt_time", "score"]),
    )


def show_heatmap(ref_metric, df):
    pivot = df.pivot(
        index="config",
        columns="period",
        values=ref_metric
    )
    # Compute average score per config
    avg_score = (df.groupby("config")[ref_metric].mean().sort_values(ascending=asc_is_better(ref_metric)))

    # Reorder pivot rows by average score
    pivot = pivot.loc[avg_score.index]

    st.subheader(f":material/grid_on: Strategy robustness heatmap ({ref_metric})")
    n_rows = st.selectbox("Configurations shown", HEATMAP_ROWS, index=1, format_func=lambda n: f"Top {n}",
                          help="Best configurations by the reference metric. All of them are in the ranking above.")

    # Colours keep the scale of all the configurations in each period, not only the ones shown
    styler = pivot.head(n_rows).style
    for period in pivot.columns:
        styler = styler.background_gradient(cmap="RdYlGn", subset=[period], vmin=pivot[period].min(), vmax=pivot[period].max())
    st.dataframe(styler, width='stretch')


def show_config_drilldown(df):
    st.subheader(":material/search: Configuration drill-down")

    config = st.selectbox(
        "Select configuration",
        options=sorted(df["config"].unique())
    )

    st.dataframe(
        df[df["config"] == config]
        .sort_values("period"),
        width='stretch',
        column_config=_column_helps(df.columns),
    )


def run():
    if not st.session_state.get('df_loaded', False):
        st.info("Upload a CSV file or download the data from Yahoo Finance")
        st.stop()

    # Get DataFrame and global settings from session state
    df = st.session_state["df"]
    settings = _get_settings()

    # Select strategy to evaluate
    strategy_key = st.selectbox(
        "Investment strategy",
        options=list(STRATEGY_BUILDERS.keys()),
        format_func=lambda k: {
            "thresholds": "Threshold-based buys + Yield-based sales",
        }[k],
    )

    # Evaluate only the periods with data in the loaded dataset
    coverage = get_periods_coverage(df, PERIODS)
    periods = {name: dates for name, dates in PERIODS.items() if coverage[name] > 0.0}
    if not periods:
        first, last = get_date_bounds(df)
        st.error(f"The loaded dataset ({first:%Y-%m-%d} to {last:%Y-%m-%d}) has no data in any evaluation period")
        st.stop()
    skipped = [name for name in PERIODS if name not in periods]
    if skipped:
        st.warning(f"Periods without data in the loaded dataset (not evaluated): {', '.join(skipped)}")
    partial = [f"{name} ({coverage[name]:.0%})" for name in periods if coverage[name] < settings.min_coverage]
    if partial:
        st.warning(f"Periods only partially covered by the loaded dataset: {', '.join(partial)}")

    st.caption(f"Initial capital {settings.initial_capital:,} €, debt yield {settings.debt_yield:.2%}, TER {settings.ter:.2%}, "
               f"fees {settings.fee_pct:.2%} (min. {settings.min_fee:,.2f} €), minimum trade {settings.min_trade_value:,.2f} €. "
               f"You can change them in :material/settings: Settings.")

    evaluate = st.button("Evaluate strategy", icon=":material/play_arrow:")
    if evaluate:
        if st.session_state.get('strategy_key', '') != strategy_key:
            st.session_state.strategy_key = strategy_key
        strategy_builder = STRATEGY_BUILDERS[st.session_state.strategy_key]

        with st.spinner(f"Building configurations..."):
            configs = build_all_configurations()

        start = time.time()
        with st.spinner(f"Evaluating {len(configs)} configurations..."):
            results = evaluate_all_configurations(strategy_builder, configs, periods, df, settings)
            st.session_state.evaluation_results = results
            # Save the settings used, to warn if they change
            st.session_state.evaluation_settings = section_values(settings, *RESULT_SECTIONS)
        end = time.time()
        st.info(f"Successfully evaluated {len(configs)} configurations in {end - start:>.2f} seconds")


    # Show results
    if st.session_state.get('evaluation_results') is not None:
        if st.session_state.get('evaluation_settings') != section_values(settings, *RESULT_SECTIONS):
            st.warning("Settings have changed since the last evaluation. Press **Evaluate strategy** to update the results.")

        # Select reference metric to choose best strategy
        ref_metric = st.selectbox(
            "Reference metric",
            options=list(REF_METRICS),
            format_func=lambda k: REF_METRICS[k],
        )

        global_results = flatten_results(st.session_state.evaluation_results)
        global_results = augment_metrics(global_results)

        st.divider()
        show_global_kpis(ref_metric, global_results)

        st.divider()
        show_global_ranking(ref_metric, global_results)

        st.divider()
        show_best_by_period(ref_metric, global_results)

        st.divider()
        show_heatmap(ref_metric, global_results)

        st.divider()
        show_config_drilldown(global_results)
