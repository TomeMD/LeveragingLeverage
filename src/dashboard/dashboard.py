import streamlit as st
import pandas as pd
from src.visualization import plot_timeseries, plot_combined_original_and_leveraged
from src.utils.utils import _chart_zoom, _show_zoomable_chart
from src.datasets.dates import filter_by_date_range


def run():
    if not st.session_state.get('df_loaded', False):
        st.info("Upload a CSV file or download the data from Yahoo Finance")
        st.stop()

    df = st.session_state["df"]
    date_col = "Date"

    selected_plot = st.selectbox("Select plot", options=st.session_state.get('available_plots', []))
    if not selected_plot:
        st.info("Select a plot to visualize data")
        st.stop()

    # Comparison between original and leveraged index
    if "Original vs Leveraged" in selected_plot:
        lev_L_str = selected_plot.split(" ")[-1]
        lev_df = st.session_state['leveraged_df'][lev_L_str]
        # Zoomed in, both series start at the first date of the window (rebased to 100 there)
        window, log_y = _chart_zoom("comparison", df[date_col])
        orig, lev = (filter_by_date_range(df, *window), filter_by_date_range(lev_df, *window)) if window else (df, lev_df)
        fig = plot_combined_original_and_leveraged(orig=orig, leveraged=lev, title=selected_plot, log_y=log_y)
        _show_zoomable_chart("comparison", fig, width='content')
        #st.markdown("Current parameters")
        #st.write(f"L = {lev_L}")
        #st.write(f"Knockout = {knockout}")
        st.download_button("Download leveraged dataset (CSV)", data=lev_df.to_csv(index=False).encode('utf-8'), file_name="leveraged.csv", mime="text/csv")

    if selected_plot == "Price over time":
        # Zoomed in, the price is rebased to 100 at the first date of the window
        window, log_y = _chart_zoom("price", df[date_col])
        data = filter_by_date_range(df, *window) if window else df
        fig = plot_timeseries(data, date_col=date_col, value_col="Adj Close", title="Price over time", log_y=log_y, normalize=window is not None)
        _show_zoomable_chart("price", fig, width='content')
