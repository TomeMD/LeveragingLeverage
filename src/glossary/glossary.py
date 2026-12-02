import streamlit as st
from dataclasses import fields
from src.glossary.terms import RESULTS, EVALUATION, STRATEGY, DATASET
from src.settings.config import Settings, DEFAULTS
from src.evaluation.evaluation import SCORE_FORMULA


def _score_formula():
    # Built from the weights used by the Evaluation page, so it always matches them
    names = {"cagr": r"\text{CAGR}", "tuw": r"\text{TUW}", "adjusted_cagr": r"\text{Adjusted CAGR}"}
    terms = " ".join(f"{'+' if t['weight'] > 0 else '-'} {abs(t['weight']):g}\\,\\widehat{{{names.get(t['metric'], t['metric'])}}}"
                     for t in SCORE_FORMULA).lstrip("+ ")
    return rf"\text{{Score}} = {terms}, \qquad \widehat{{x}} = \frac{{x - \min(x)}}{{\max(x) - \min(x)}}"


def _matches(query, *texts):
    return not query or any(query.lower() in t.lower() for t in texts)


def _show_terms(terms, query):
    shown = 0
    for key, term in terms.items():
        if not _matches(query, term.name, term.short, term.definition):
            continue
        shown += 1
        with st.expander(term.name):
            st.markdown(term.definition or term.short)
            formula = _score_formula() if key == "score" else term.formula
            if formula:
                st.latex(formula)
            if term.example:
                st.markdown(f"*Example:* {term.example}")
    return shown


def run():
    st.markdown("What each metric and parameter of the app means. The same short texts appear as tooltips "
                "next to the metrics, table columns and inputs.")
    query = st.text_input("Search", placeholder="CAGR, debt, rotate...", label_visibility="collapsed")

    shown = 0
    st.subheader(":material/science: Backtest results")
    shown += _show_terms(RESULTS, query)
    st.subheader(":material/analytics: Strategy parameters")
    shown += _show_terms(STRATEGY, query)
    st.subheader(":material/leaderboard: Evaluation")
    shown += _show_terms(EVALUATION, query)

    # Global parameters: their texts live with the settings themselves
    st.subheader(":material/settings: Global parameters (Settings)")
    for f in fields(Settings):
        if _matches(query, f.metadata["label"], f.metadata["help"]):
            shown += 1
            with st.expander(f.metadata["label"]):
                st.markdown(f.metadata["help"])
                st.caption(f"Default value: {getattr(DEFAULTS, f.name):,}")

    st.subheader(":material/info: Dataset Info")
    shown += _show_terms(DATASET, query)

    if query and not shown:
        st.info(f"Nothing matches \"{query}\"")
