import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forexalt.interface.toast import run_with_toast
from forexalt.models.linear_model import prepare_monthly_data

METRICS_PATH = Path(__file__).resolve().parents[2] / "models" / "linear_model_metrics.json"
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "linear_model.pkl"


@st.cache_resource(show_spinner=False)
def _load_pipeline():
    """Load the trained sklearn pipeline from disk (cached across reruns)."""
    return pickle.loads(MODEL_PATH.read_bytes())


@st.cache_resource(show_spinner=False)
def load_metrics():
    if not METRICS_PATH.exists():
        return None
    try:
        return json.loads(METRICS_PATH.read_text())
    except Exception:
        return None


def get_predict_fn():
    """
    Build and return a prediction function using the trained pipeline.

    The returned callable takes a raw DataFrame (daily data with EURUSD and
    macro features), prepares monthly features via `prepare_monthly_data`,
    builds the feature matrix X in the same way as during training, and
    returns:

        (p_{t+1}, r_hat)

    where:
    - p_{t+1}: predicted EUR/USD at t+1
    - r_hat: predicted relative change (p_{t+1} / p_t - 1)
    """
    pipe = _load_pipeline()
    feat_names = pipe.named_steps["preprocessor"].transformers_[0][2]

    def _predict_next(df_raw: pd.DataFrame) -> tuple[float, float]:
        base = prepare_monthly_data(df_raw)
        X = pd.DataFrame(index=base.index)

        for col in feat_names:
            if col.endswith("_change"):
                X[col] = base[col[:-7]].diff(1)
            else:
                X[col] = base[col]

        X = X.dropna()

        r_hat = float(pipe.predict(X.iloc[[-1]])[0])
        p_t = float(df_raw["EURUSD"].dropna().iloc[-1])
        return p_t * (1.0 + r_hat), r_hat

    return _predict_next


def render_prediction(df: pd.DataFrame) -> None:
    """
    Render the 'Prediction' page.

    - Allows optional overrides of last macro values (CPI, unemployment, Fed rate).
    - Runs the t→t+1 model.
    - Shows the predicted point on top of the last EUR/USD history.
    """
    st.markdown(
        '<div class="fx-hero"><h1>📈 Prediction</h1>'
        "<p>Predict the next EUR/USD level from monthly features.</p>",
        unsafe_allow_html=True,
    )

    if df.empty:
        st.warning("No data available.")
        return

    if "EURUSD" not in df.columns:
        if "USD_EUR" in df.columns:
            df = df.copy()
            df["EURUSD"] = 1.0 / pd.to_numeric(df["USD_EUR"], errors="coerce")
        else:
            st.error("Columns `EURUSD` or `USD_EUR` are required.")
            return
    if not MODEL_PATH.exists():
        st.error(f"Model file not found at: {MODEL_PATH}")
        return

    last = df.iloc[-1]
    v_cpi = float(last.get("US_CPI", np.nan))
    v_un = float(last.get("US_u", np.nan))
    v_fed = float(last.get("fed_ir", np.nan))

    with st.expander("Advanced mode", expanded=False):
        c1, c2, c3 = st.columns(3)
        infl = c1.number_input(
            "Percent US Inflation (US_CPI)",
            value=v_cpi if np.isfinite(v_cpi) else 0.0,
            step=0.1,
            format="%.2f",
        )
        unem = c2.number_input(
            "Percent US Unemployment (US_u)",
            value=v_un if np.isfinite(v_un) else 0.0,
            step=0.1,
            format="%.2f",
        )
        rate = c3.number_input(
            "Percent US Policy Rate (fed_ir)",
            value=v_fed if np.isfinite(v_fed) else 0.0,
            step=0.1,
            format="%.2f",
        )

    use_overrides = st.checkbox("Use these overrides", value=False)

    predict_fn = get_predict_fn()

    metrics = load_metrics()

    if metrics:
        st.markdown("### 📊 Model Performance on Test Set")

        c1, c2, c3 = st.columns(3)
        c1.metric("R²", f"{metrics['r2']:.4f}")
        c2.metric("MAE", f"{metrics['mae']:.6f}")
        c3.metric("RMSE", f"{metrics['rmse']:.6f}")
    else:
        st.info("Model performance metrics not found.")

    if st.button("Predict t+1", type="primary", use_container_width=True):

        def _predict():
            df_use = df.copy()
            if use_overrides:
                idx = df_use.index[-1]
                df_use.at[idx, "US_CPI"] = infl
                df_use.at[idx, "US_u"] = unem
                df_use.at[idx, "fed_ir"] = rate
            return predict_fn(df_use)

        p_t1, r_hat = run_with_toast(
            _predict,
            message="Running prediction…",
        )

        st.success(f"Predicted EUR/USD at t+1: **{p_t1:.5f}**  " f"(Δ ≈ {r_hat*100:.2f}% vs last)")

        lookback = min(200, len(df))
        hist_x = df["date"].iloc[-lookback:]
        hist_y = df["EURUSD"].astype(float).iloc[-lookback:]

        last_date = pd.to_datetime(df["date"].iloc[-1])
        freq = (
            df["date"].diff().dropna().mode().iloc[0]
            if len(df["date"]) >= 2
            else pd.Timedelta(days=1)
        )
        t1 = last_date + freq

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=hist_x,
                y=hist_y,
                mode="lines",
                name="EUR/USD",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[t1],
                y=[p_t1],
                mode="markers",
                name="Prediction t+1",
            )
        )
        fig.update_layout(
            title="EUR/USD — Last observations & next (t+1) prediction",
            xaxis_title="Date",
            yaxis_title="EUR/USD",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
            ),
            height=520,
            margin=dict(l=40, r=20, t=60, b=40),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Click **Predict t+1** to run the model on the latest data.")
