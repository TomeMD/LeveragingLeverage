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
from src.glossary import glossary
from src.paths import ensure_project_dirs, IMG_DIR


def dataset_info():
    # Placeholder page until Dataset Info is implemented
    st.info("Dataset info is not yet implemented")


def main():
    # Set Streamlit page configuration
    st.set_page_config(page_title="Leveraging Leverage", page_icon=str(IMG_DIR / "logo_icon.svg"), layout="wide")
    # Full logo in the sidebar, only the icon when the sidebar is collapsed
    st.logo(str(IMG_DIR / "logo.svg"), icon_image=str(IMG_DIR / "logo_icon.svg"), size="large")

    # Ensure data and logs directories exist
    ensure_project_dirs()

    # Pages in the top navigation bar (each page is a run() function, so it needs its own url_path)
    page = st.navigation([
        st.Page(dashboard.run, title="Dashboard", icon=":material/dashboard:", url_path="dashboard", default=True),
        st.Page(backtest.run, title="Backtest", icon=":material/science:", url_path="backtest"),
        st.Page(evaluation.run, title="Evaluation", icon=":material/leaderboard:", url_path="evaluation"),
        st.Page(settings.run, title="Settings", icon=":material/settings:", url_path="settings"),
        st.Page(dataset_info, title="Dataset Info", icon=":material/info:", url_path="dataset-info"),
        st.Page(glossary.run, title="Help", icon=":material/help:", url_path="help"),
    ], position="top")

    st.title("Leveraging Leverage")

    # Load sidebar
    sidebar.run()

    # Load selected page
    page.run()


# Streamlit runs this script as "__main__". The worker processes of the parallel evaluation import it again
# as "__mp_main__" (multiprocessing does it with the main script), and there the app must not run
if __name__ == "__main__":
    main()
