# app.py — launcher/initializer (English)
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="ForeXalt", page_icon="💹", layout="wide")

# (optional) global style
try:
    from src.interface.assets.style import apply_forexalt_style
    apply_forexalt_style()
except Exception:
    pass

@st.cache_data(show_spinner=False)
def load_model_data() -> pd.DataFrame:
    csv_path = Path(__file__).resolve().parents[0] / "data" / "processed" / "data_for_model.csv"
    df = pd.read_csv(csv_path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    # Ensure USD_EUR exists (fallback from EURUSD)
    if "EURUSD" in df.columns and "USD_EUR" not in df.columns:
        df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")
    return df

# Expose loader (and optional predict_fn) to all pages
st.session_state["load_model_data"] = load_model_data
# st.session_state["predict_fn"] = your_model_predict_function  # when ready

# Make "Home" the landing page (requires Streamlit ≥1.29)
try:
    st.switch_page("pages/1_Home.py")
except Exception:
    # Fallback message if running an older Streamlit
    st.title("ForeXalt")
    st.info("Please open **Home** from the left menu.")
