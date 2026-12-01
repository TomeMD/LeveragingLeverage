import pandas as pd


def filter_by_date_range(df, start, end, date_col="Date"):
    # Rows between start and end, both included (dates can be strings, dates or datetimes)
    start_dt, end_dt = pd.to_datetime(start), pd.to_datetime(end)
    return df[(df[date_col] >= start_dt) & (df[date_col] <= end_dt)].copy()


def get_date_bounds(df, date_col="Date"):
    # First and last dates of the dataset
    return df[date_col].min(), df[date_col].max()
