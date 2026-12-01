import sys
from pathlib import Path

# Add project root to sys.path so that imports with 'src' can be resolved without setting PYTHONPATH
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st
from src.sidebar import sidebar
from src.dashboard import dashboard
from src.backtest import backtest
from src.evaluation import evaluation
from src.settings import settings
from src.paths import ensure_project_dirs

# Page style
STYLE = """
<style>
/* Radio container */
div[role="radiogroup"] {
    display: flex;
    gap: 0.5rem;
    border-bottom: 1px solid #e0e0e0;
    padding-bottom: 0.5rem;
    margin-bottom: 0.5rem;
}

/* Options config */
div[role="radio"] {
    padding: 0.4rem 0.2rem;
    border-radius: 6px 6px 0 0;
    background-color: #f5f5f5;
    border: 1px solid transparent;
    font-weight: 500;
}

/* Hover */
div[role="radio"]:hover {
    background-color: #eaeaea;
}

/* Selected option */
div[role="radio"][aria-checked="true"] {
    background-color: white;
    border: 1px solid #e0e0e0;
    border-bottom: 2px solid white;
}
</style>
"""


def main():
    # Set Streamlit page configuration
    st.set_page_config(page_title="Leverage Strategy", page_icon="📈", layout="wide")

    # Ensure data and logs directories exist
    ensure_project_dirs()

    st.title("📈 Leveraging Leverage")

    # Load style
    st.markdown(STYLE, unsafe_allow_html=True)

    # Load page selector
    page = st.radio(
        "Navigation",
        ["📊 Dashboard", "🧪 Backtest", "🧠 Evaluation", "ℹ️ Dataset Info", "⚙️ Settings"],
        horizontal=True,
        key="page",
        label_visibility="collapsed",
    )

    # Load sidebar
    sidebar.run()

    # Load selected page
    if page == "📊 Dashboard":
        dashboard.run()

    elif page == "🧪 Backtest":
        backtest.run()

    elif page == "🧠 Evaluation":
        evaluation.run()

    elif page == "ℹ️ Dataset Info":
        st.info("Dataset info is not yet implemented")

    elif page == "⚙️ Settings":
        settings.run()


# Streamlit runs this script as "__main__". The worker processes of the parallel evaluation import it again
# as "__mp_main__" (multiprocessing does it with the main script), and there the app must not run
if __name__ == "__main__":
    main()
