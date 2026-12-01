import streamlit as st
from datetime import date
from src.sidebar.utils import load_csv, download_dataset
from src.utils.utils import _add_available_plot, _reset_session, _clear_data_and_logs, _set_dataset, _get_settings
from src.datasets.leverage import leverage_dataset


def run():
    st.sidebar.header("Data source")
    data_source = st.sidebar.radio("Source", ("CSV file", "Yahoo Finance"))

    if data_source == "CSV file":
        uploaded_file = st.sidebar.file_uploader("Upload a CSV file", type=["csv"])
        if uploaded_file is not None:
            # Load dataset and save in session state, only when a new file is uploaded
            if uploaded_file.file_id != st.session_state.get('csv_file_id'):
                try:
                    df = load_csv(uploaded_file)
                    _set_dataset(df)
                    st.session_state['csv_file_id'] = uploaded_file.file_id
                    st.sidebar.success("CSV loaded")
                except Exception as e:
                    st.sidebar.error(f"Error reading CSV file: {e}")
            else:
                st.sidebar.success("CSV loaded")
    else:
        st.sidebar.markdown("Download data from Yahoo Finance")
        ticker = st.sidebar.selectbox("Ticker", options=["sp500", "nasdaq"])
        interval = st.sidebar.selectbox("Interval", options=["daily", "monthly"])
        start_year = st.sidebar.number_input("Start year", min_value=1900, max_value=date.today().year, value=1927, step=1)
        if st.sidebar.button("Download"):
            # Download dataset and save in session state
            try:
                df = download_dataset(ticker=ticker, interval=interval, start_year=int(start_year), save=True)
                _set_dataset(df)
                st.sidebar.success("Dataset downloaded")
            except Exception as e:
                st.sidebar.error(f"Error downloading {ticker} from Yahoo Finance: {e}")

    if st.session_state.get('df_loaded', False):
        _add_available_plot("Price over time")
        df = st.session_state['df']

        # Leveraged assets and backtests assume one row per trading day (TER, MA200 and lookbacks are counted in rows)
        if df['Date'].diff().dt.days.median() > 4:
            st.sidebar.warning("This dataset does not look daily. Leveraged assets and backtests assume one row per "
                               "trading day, so their results will not be realistic.")

        st.sidebar.markdown("#### Create leveraged dataset")
        lev_L = st.sidebar.number_input("Leverage Factor (L)", value=3.0, step=0.5)
        knockout = st.sidebar.checkbox("Zero knockout (Ignore negative returns)", value=True)
        if st.sidebar.button("Create"):
            try:
                lev_df = leverage_dataset(df, L=lev_L, knockout_zero=knockout, ter_annual=_get_settings().ter)
                st.session_state.setdefault('leveraged_df', {})[f"x{lev_L}"] = lev_df
                st.session_state['leveraged_created'] = True
                _add_available_plot(f"Original vs Leveraged x{lev_L}")
                st.sidebar.success("Leveraged dataset successfully created")
            except Exception as e:
                st.sidebar.error(f"Error while creating leveraged dataset: {e}")


    st.sidebar.markdown("---")
    if st.sidebar.button("Clean cache"):
        _reset_session()
        st.rerun()
    if st.sidebar.button("Clean data and logs"):
        _clear_data_and_logs()
        st.rerun()