import os
import time
import pandas as pd
import streamlit as st
from src.evaluation.batch_evaluation import evaluate_all_configurations, get_periods_coverage
from src.backtest.strategy.builders import STRATEGY_BUILDERS
from src.evaluation.configs import build_all_configurations, build_periods, DEFAULT_PERIOD_YEARS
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


def select_periods(available, coverage):
    """Periods to evaluate: a table with a checkbox per period and "Select all" above it.
    Returns the names of the selected periods, in chronological order."""
    names = list(available)
    # The first time, or with another dataset (other periods with data), all the periods are selected
    if st.session_state.get("evaluation_period_names") != names:
        st.session_state["evaluation_period_names"] = names
        st.session_state["evaluation_periods"] = names
        st.session_state["evaluation_periods_table"] = st.session_state.get("evaluation_periods_table", 0) + 1
    # The selection is kept out of the widgets, whose state is lost when the page is not shown
    selected = st.session_state["evaluation_periods"]
    table_key = f"evaluation_periods_table_{st.session_state['evaluation_periods_table']}"

    def on_select_all():
        st.session_state["evaluation_periods"] = names if st.session_state["evaluation_select_all"] else []
        st.session_state["evaluation_periods_table"] += 1  # New table with the new checkboxes

    def on_edit():
        use = [name in selected for name in names]
        for row, changes in st.session_state[table_key]["edited_rows"].items():
            use[int(row)] = changes.get("Use", use[int(row)])
        st.session_state["evaluation_periods"] = [name for name, u in zip(names, use) if u]
        st.session_state["evaluation_periods_table"] += 1  # The table starts again from the saved selection

    # "Select all" is checked only while every period is checked
    st.session_state["evaluation_select_all"] = len(selected) == len(names)
    with st.expander(f"Periods to evaluate: {len(selected)} of {len(names)}", key="evaluation_periods_expander"):
        st.checkbox("Select all", key="evaluation_select_all", on_change=on_select_all)
        table = pd.DataFrame({
            "Use": [name in selected for name in names],
            "Period": names,
            "From": [pd.Timestamp(available[name][0]).date() for name in names],
            "To": [pd.Timestamp(available[name][1]).date() for name in names],
            "Coverage": [coverage[name] for name in names],
        })
        st.data_editor(table, key=table_key, on_change=on_edit, hide_index=True, height=35 * (len(names) + 1) + 3,
                       disabled=["Period", "From", "To", "Coverage"], column_config={
                           "Use": st.column_config.CheckboxColumn(help="Evaluate this period"),
                           "Period": st.column_config.Column(help=tip("period")),
                           "Coverage": st.column_config.ProgressColumn(help=tip("coverage"), format="percent", min_value=0, max_value=1),
                       })
    return list(selected)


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

    # Select strategy to evaluate, and the length of the periods in which the dataset is split
    c1, c2 = st.columns([3, 1])
    strategy_key = c1.selectbox(
        "Investment strategy",
        options=list(STRATEGY_BUILDERS.keys()),
        format_func=lambda k: {
            "thresholds": "Threshold-based buys + Yield-based sales",
        }[k],
    )
    # The state of the input is lost when the page is not shown, so its value is also kept apart
    if "evaluation_period_years" not in st.session_state:
        st.session_state["evaluation_period_years"] = st.session_state.get("evaluation_period_years_saved", DEFAULT_PERIOD_YEARS)
    years = c2.number_input("Period length (years)", min_value=1, max_value=50, step=1, key="evaluation_period_years",
                            help="The loaded dataset is split into consecutive periods of this length from its first date "
                                 "(the last one also takes the remaining time when it is shorter). Every configuration is "
                                 "backtested once per period, so short periods make the evaluation much longer: 5 years or "
                                 "more is recommended.")
    st.session_state["evaluation_period_years_saved"] = years

    # Periods of the loaded dataset (without the ones with too little data to backtest, e.g. after a gap in the data)
    first, last = get_date_bounds(df)
    periods = build_periods(first, last, years)
    coverage = get_periods_coverage(df, periods)
    periods = {name: dates for name, dates in periods.items() if coverage[name] > 0.0}
    if not periods:
        st.error(f"The loaded dataset ({first:%Y-%m-%d} to {last:%Y-%m-%d}) is too short to evaluate: a period needs at least two dates")
        st.stop()
    if years < 3:
        st.warning(f"{len(periods)} periods of {years} year{'s' if years > 1 else ''}: every configuration is backtested in each "
                   f"of them, so the evaluation takes much longer and the results have many periods. 5 years or more is recommended.")

    # Periods chosen by the user
    selected = select_periods(periods, coverage)
    periods = {name: periods[name] for name in selected}
    partial = [f"{name} ({coverage[name]:.0%})" for name in periods if coverage[name] < settings.min_coverage]
    if partial:
        st.warning(f"Periods only partially covered by the loaded dataset: {', '.join(partial)}")

    st.caption(f"Initial capital {settings.initial_capital:,} €, debt yield {settings.debt_yield:.2%}, TER {settings.ter:.2%}, "
               f"fees {settings.fee_pct:.2%} (min. {settings.min_fee:,.2f} €), minimum trade {settings.min_trade_value:,.2f} €. "
               f"You can change them in :material/settings: Settings.")

    evaluate = st.button("Evaluate strategy", icon=":material/play_arrow:")
    if evaluate and not periods:
        st.error("Select at least one period to evaluate")
    elif evaluate:
        if st.session_state.get('strategy_key', '') != strategy_key:
            st.session_state.strategy_key = strategy_key
        strategy_builder = STRATEGY_BUILDERS[st.session_state.strategy_key]

        with st.spinner(f"Building configurations..."):
            configs = build_all_configurations()

        start = time.time()
        workers = getattr(os, "process_cpu_count", os.cpu_count)() or 1  # One process per CPU by default
        with st.spinner(f"Evaluating {len(configs)} configurations over {len(periods)} periods using {workers} CPU cores, this may take a while..."):
            results = evaluate_all_configurations(strategy_builder, configs, periods, df, workers, settings)
            st.session_state.evaluation_results = results
            # Save the settings and periods used, to warn if they change
            st.session_state.evaluation_settings = section_values(settings, *RESULT_SECTIONS)
            st.session_state.evaluation_periods_used = list(periods)
        end = time.time()
        combinations = len(configs) * len(periods)
        st.info(f"Successfully evaluated {len(configs):,.0f} configurations over {len(periods)} periods ({combinations:,.0f} tests) "
                f"with {workers} CPU cores in {end - start:>.2f} seconds ({combinations / (end - start):,.0f} tests/sec)")

    # Show results
    if st.session_state.get('evaluation_results') is not None:
        if st.session_state.get('evaluation_settings') != section_values(settings, *RESULT_SECTIONS):
            st.warning("Settings have changed since the last evaluation. Press **Evaluate strategy** to update the results.")
        if st.session_state.get('evaluation_periods_used') != list(periods):
            st.warning("The selected periods have changed since the last evaluation. Press **Evaluate strategy** to update the results.")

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
