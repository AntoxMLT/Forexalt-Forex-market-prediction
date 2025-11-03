# pages/1_Home.py
import streamlit as st
import pandas as pd


from src.interface.assets.style import apply_forexalt_style
apply_forexalt_style()


st.title("🏠 Home")

load_model_data = st.session_state.get("load_model_data")
if load_model_data is None:
    st.error("Data loader not available. Please launch the app via app.py.")
    st.stop()

df = load_model_data()

st.markdown(
    """
    ### Welcome to ForeXalt
    This demo app lets you:
    - 📊 Explore USD/EUR exchange rates
    - 📈 Run a simple *demo* prediction

    ---
    Data source: **data_for_model.csv**.
    """
)

if df is not None and not df.empty:
    c1, c2 = st.columns(2)
    c1.metric("Number of observations", len(df))
    c2.metric("Date range", f"{df['date'].min().date()} → {df['date'].max().date()}")

    with st.expander("Data preview (first 10 rows)"):
        st.dataframe(df.head(10), use_container_width=True)
else:
    st.warning("No data available.")
