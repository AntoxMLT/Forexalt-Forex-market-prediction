# pages/2_Rates.py
import streamlit as st
import pandas as pd

try:
    from src.interface.assets.style import apply_forexalt_style
    apply_forexalt_style()
except Exception:
    pass

# If you have your own Plotly builder:
from src.analysis.trend_plot import plot_exchange_rate  # your existing helper

st.title("Exchange Rate (USD/EUR)")

load_model_data = st.session_state.get("load_model_data")
if load_model_data is None:
    st.error("Data loader not available. Please launch the app via app.py.")
    st.stop()

df = load_model_data()
if df is None or df.empty:
    st.warning("No data available.")
    st.stop()

# Ensure USD_EUR
if "USD_EUR" not in df.columns:
    if "EURUSD" in df.columns:
        df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")
    else:
        st.error("Column `USD_EUR` or `EURUSD` is required.")
        st.stop()

# Period selector
min_d, max_d = df["date"].min(), df["date"].max()
d1, d2 = st.slider(
    "Select period:",
    min_value=min_d.to_pydatetime(),
    max_value=max_d.to_pydatetime(),
    value=(min_d.to_pydatetime(), max_d.to_pydatetime()),
    format="YYYY-MM-DD",
)

subset = df[(df["date"] >= d1) & (df["date"] <= d2)][["date", "USD_EUR"]].dropna()

# Plot with your green/white layout
fig = plot_exchange_rate(subset, "USD_EUR", ma_window=30)
st.plotly_chart(fig, use_container_width=True)

with st.expander("Recent rows"):
    st.dataframe(subset.tail(20), use_container_width=True)
