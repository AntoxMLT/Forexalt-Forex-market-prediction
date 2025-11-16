import pandas as pd
import streamlit as st

@st.cache_data(show_spinner=False)
def load_model_data() -> pd.DataFrame:
    """Load the main CSV used by the app."""
    df = pd.read_csv("data/processed/data_for_model.csv")

    if "date" not in df.columns:
        st.error(
            "`date` column not found in data/processed/data_for_model.csv. "
            f"Available columns: {list(df.columns)}"
        )
        return pd.DataFrame()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return (
        df.dropna(subset=["date"])
        .sort_values("date")
        .reset_index(drop=True)
    )
