import pandas as pd


def fmt(series):
    """Snapshot labels as text: 'YYYY-MM-DD' (weekly runs) or 'YYYY-MM-DD HH:MM:SS' (per-commit runs)."""
    s = series.astype(str).str.strip().str.replace("T", " ", regex=False)
    full = s.str.contains(":")
    with_time = pd.to_datetime(s.where(full).str[:19], format="%Y-%m-%d %H:%M:%S",
                               errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    date_only = pd.to_datetime(s.where(~full).str[:10], format="%Y-%m-%d",
                               errors="coerce").dt.strftime("%Y-%m-%d")
    return with_time.fillna(date_only)
