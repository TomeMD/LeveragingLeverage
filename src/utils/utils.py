import streamlit as st
import os

from src.paths import DATA_DIR, LOGS_DIR
from src.settings.config import Settings

# Session state keys computed from the loaded dataset (they must be removed when the dataset changes)
DERIVED_KEYS = ['leveraged_df', 'leveraged_created', 'available_plots', 'backtest_data', 'data_params',
                'backtest_run', 'evaluation_results', 'evaluation_settings']


def _add_available_plot(title):
    plots = st.session_state.setdefault('available_plots', [])
    if title not in plots:
        plots.append(title)


def _get_settings():
    # Global settings of the session (edited in the Settings page, the defaults until then)
    return st.session_state.setdefault('settings', Settings())


def _set_dataset(df):
    # Remove everything computed with the previous dataset
    for k in DERIVED_KEYS:
        st.session_state.pop(k, None)
    st.session_state['df'] = df
    st.session_state['df_loaded'] = True


def _reset_session():
    for k in ['df', 'df_loaded', 'csv_file_id'] + DERIVED_KEYS:
        st.session_state.pop(k, None)


def _clear_dir(d):
    if os.path.isdir(d):
        for f in os.listdir(d):
            file_path = d / f
            if os.path.isfile(file_path):
                os.remove(file_path)


def _clear_logs():
    _clear_dir(LOGS_DIR)


def _clear_data():
    _clear_dir(DATA_DIR)


def _clear_data_and_logs():
    _clear_data()
    _clear_logs()


def _show_day_range_slider(df):
    # Add days range slider
    min_day = int(df['Days'].min())
    max_day = int(df['Days'].max())
    start_day, end_day = st.slider("Days range slider", min_value=min_day, max_value=max_day, value=(min_day, max_day), step=1)
    return start_day, end_day
