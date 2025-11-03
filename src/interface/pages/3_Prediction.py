# pages/3_Prediction.py
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

try:
    from src.interface.assets.style import apply_forexalt_style
    apply_forexalt_style()
except Exception:
    pass

st.title("📈 Prediction (t ➜ t+1)")

st.markdown(
    """
    This page uses the **latest observation (t)** from the pipeline as **inputs** to predict **t+1**.
    You can **keep pipeline macro values** or **override** them manually.
    """
)

load_model_data = st.session_state.get("load_model_data")
if load_model_data is None:
    st.error("Data loader not available. Please launch the app via app.py.")
    st.stop()

df = load_model_data()
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna(subset=["date"]).sort_values("date")

# Ensure USD_EUR for display
if "USD_EUR" not in df.columns and "EURUSD" in df.columns:
    df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")
if "USD_EUR" not in df.columns:
    st.error("Neither `USD_EUR` nor `EURUSD` is available.")
    st.stop()

last_row = df.iloc[-1]

# Pipeline macro values (if present)
infl_pipeline = float(last_row["CPIAUCSL"]) if "CPIAUCSL" in df.columns and pd.notna(last_row["CPIAUCSL"]) else None
unem_pipeline = float(last_row["UNRATE"])   if "UNRATE"   in df.columns and pd.notna(last_row["UNRATE"])   else None
rate_pipeline = float(last_row["FEDFUNDS"]) if "FEDFUNDS" in df.columns and pd.notna(last_row["FEDFUNDS"]) else None

use_pipeline = st.checkbox("Use **pipeline macro values (t)**", value=True)

c1, c2, c3 = st.columns(3)
if use_pipeline:
    c1.metric("US Inflation (CPI)", f"{infl_pipeline if infl_pipeline is not None else '—'}")
    c2.metric("US Unemployment (UNRATE)", f"{unem_pipeline if unem_pipeline is not None else '—'}")
    c3.metric("US Interest Rate (FEDFUNDS)", f"{rate_pipeline if rate_pipeline is not None else '—'}")
    infl, unem, rate = infl_pipeline, unem_pipeline, rate_pipeline
else:
    c1_help = c1.number_input("US Inflation (CPI)", value=float(infl_pipeline) if infl_pipeline is not None else 3.0, step=0.1)
    c2_help = c2.number_input("US Unemployment (UNRATE)", value=float(unem_pipeline) if unem_pipeline is not None else 4.0, step=0.1)
    c3_help = c3.number_input("US Interest Rate (FEDFUNDS)", value=float(rate_pipeline) if rate_pipeline is not None else 5.0, step=0.1)
    infl, unem, rate = c1_help, c2_help, c3_help

# Optional demo path
colA, colB = st.columns(2)
simulate_path = colA.checkbox("Simulate a path (demo)", value=False, help="Demo visual. Production will return only t+1.")
H = int(colB.slider("Simulation horizon (if enabled)", 5, 60, 20))

# --- Demo predictor (replace with your model later)
def _demo_predict_next(price_t: float, infl, unem, rate) -> float:
    w_infl, w_unem, w_rate = -0.05, 0.03, -0.04
    drift = 1.0 + 0.0005 + 0.0002 * (
        (w_infl * (0 if infl is None else infl)) +
        (w_unem * (0 if unem is None else unem)) +
        (w_rate * (0 if rate is None else rate))
    )
    return float(price_t * drift)

predict_fn = st.session_state.get("predict_fn", None)

if st.button("Predict t+1", type="primary", use_container_width=True):
    p_t = float(df["USD_EUR"].iloc[-1])

    x_t = {
        "USD_EUR_t": p_t,
        "CPIAUCSL_t": infl,
        "UNRATE_t": unem,
        "FEDFUNDS_t": rate,
    }

    if callable(predict_fn):
        try:
            p_t1 = float(predict_fn(x_t))
        except Exception as e:
            st.warning(f"predict_fn failed ({e}). Falling back to demo mode.")
            p_t1 = _demo_predict_next(p_t, infl, unem, rate)
    else:
        p_t1 = _demo_predict_next(p_t, infl, unem, rate)

    # Build display
    hist_lookback = min(200, len(df))
    hist_x = df["date"].iloc[-hist_lookback:]
    hist_y = df["USD_EUR"].iloc[-hist_lookback:]

    last_date = df["date"].iloc[-1]
    if len(df["date"]) >= 2:
        freq = df["date"].diff().dropna().mode().iloc[0]
    else:
        freq = pd.Timedelta(days=1)
    t1 = last_date + freq

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist_x, y=hist_y, mode="lines", name="History"))

    if simulate_path:
        ret = np.log(df["USD_EUR"].astype(float)).diff().dropna()
        sigma = float(ret.tail(min(90, len(ret))).std()) if len(ret) else 0.004
        shocks = np.random.normal(0, sigma, size=H)
        path = np.exp(np.log(p_t1) + np.cumsum(shocks))
        pred_x = [t1 + i * freq for i in range(H)]
        fig.add_trace(go.Scatter(x=pred_x, y=path, mode="lines+markers", name="Simulation (demo)", line=dict(dash="dash")))
        fig.add_trace(go.Scatter(x=[t1], y=[path[0]], mode="markers", name="Prediction t+1"))
    else:
        fig.add_trace(go.Scatter(x=[t1], y=[p_t1], mode="markers", name="Prediction t+1"))

    fig.update_layout(
        title="USD/EUR — History (t) vs Prediction (t+1)",
        xaxis_title="Date",
        yaxis_title="USD/EUR",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=520,
        margin=dict(l=40, r=20, t=60, b=40),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.success(f"Predicted value at t+1: **{p_t1:.5f}** (USD/EUR)")
else:
    st.info("Click **Predict t+1** to use the latest pipeline observation (t).")
