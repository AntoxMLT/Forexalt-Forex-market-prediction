import json
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import tensorflow as tf

from forexalt.interface.toast import run_with_toast

logger = logging.getLogger(__name__)
project_root = Path(__file__).resolve().parents[4]
DATA_FILE_NAME = "df_live_data.csv"
DATA_PATH = project_root / "data" / "processed" / DATA_FILE_NAME


logger.setLevel(logging.INFO)


if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

MODEL_NAME = "lstm_model"
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / f"{MODEL_NAME}.keras"
SCALER_PATH = Path(__file__).resolve().parents[2] / "models" / "lstm_scaler.pkl"
METRICS_PATH = Path(__file__).resolve().parents[2] / "models" / "lstm_model_metrics.json"
SEQ_LEN = 60
TARGET_IDX = 0


@st.cache_data(show_spinner="Loading historical data...")
def load_historical_data() -> pd.DataFrame:
    """
    Loads the DataFrame from the specified path and ensures dates are correctly indexed.
    The function also standardizes column names for OHLC data (Open, High, Low, Close/EURUSD)
    and converts necessary columns to numeric types.
    """
    if not DATA_PATH.exists():
        st.error(f"Data file not found at: {DATA_PATH}")
        return pd.DataFrame()

    try:
        df = pd.read_csv(
            DATA_PATH,
            index_col="date",
            parse_dates=True,
        )
        if "Adj Close" in df.columns and "EURUSD" not in df.columns:
            df.rename(columns={"Adj Close": "EURUSD"}, inplace=True)

        cols_to_convert = ["Open", "High", "Low", "EURUSD"] + [
            col
            for col in ["US_CPI", "EU_CPI", "US_TY10", "EU_TY10", "US_u", "fed_ir"]
            if col in df.columns
        ]

        for col in cols_to_convert:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df.dropna(subset=["EURUSD"])

    except Exception as e:
        st.error(f"Error loading or processing the data file: {e}")
        return pd.DataFrame()


@st.cache_resource(show_spinner=False)
def _load_lstm_assets():
    """Load the trained Keras model and the StandardScaler (cached across reruns)."""
    if not MODEL_PATH.exists():
        st.error(f"Keras Model not found at: {MODEL_PATH}")
        raise FileNotFoundError(f"Keras Model not found at: {MODEL_PATH}")

    model = tf.keras.models.load_model(str(MODEL_PATH))
    if not SCALER_PATH.exists():
        st.error(f"Scaler not found at: {SCALER_PATH}")
        raise FileNotFoundError(f"Scaler not found at: {SCALER_PATH}")

    with open(SCALER_PATH, "rb") as f:
        scaler = pickle.load(f)

    return model, scaler


@st.cache_resource(show_spinner=False)
def load_metrics():
    if not METRICS_PATH.exists():
        return None
    try:
        return json.loads(METRICS_PATH.read_text())
    except Exception:
        return None


def prepare_daily_features(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Running daily feature engineering and hybrid lagging...")
    data_proc = df.copy()
    if "date" in data_proc.columns:
        data_proc["date"] = pd.to_datetime(data_proc["date"])
        data_proc = data_proc.set_index("date")
    elif not isinstance(data_proc.index, pd.DatetimeIndex):
        data_proc.index = pd.to_datetime(data_proc.index)
    y_targ = data_proc["EURUSD"].copy()
    y_targ.name = "eurusd"
    us_inf_yoy = data_proc["US_CPI"].pct_change(260) * 100
    eu_inf_yoy = data_proc["EU_CPI"]
    inf_spread = (us_inf_yoy - eu_inf_yoy).rename("inf_spread")
    yield_spread = (data_proc["US_TY10"] - data_proc["EU_TY10"]).rename("yield_spread")
    unemp = data_proc["US_u"].rename("US_Unemployment")
    fed = data_proc["fed_ir"].rename("Fed_Rate")

    logger.info("Applying Hybrid Lags (Market=1 day, Macro=22 days).")
    MARKET_LAG = 1
    MACRO_LAG = 22

    df_daily = pd.concat(
        [
            y_targ,
            inf_spread.shift(MACRO_LAG),
            unemp.shift(MACRO_LAG),
            yield_spread.shift(MARKET_LAG),
            fed.shift(MARKET_LAG),
        ],
        axis=1,
    )
    df_daily = df_daily.dropna()

    return df_daily


def simulate_gbm_from_lstm(
    last_actual_price, lstm_pred_t1, mu, sigma, drift_window, n_days, n_sims
):
    np.random.seed(44)
    dt = 1
    simulation_matrix = np.zeros((n_days + 1, n_sims))
    simulation_matrix[0] = lstm_pred_t1

    for i in range(n_sims):
        for t in range(1, n_days + 1):
            z = np.random.standard_normal()
            drift = (mu - 0.5 * sigma**2) * dt
            diffusion = sigma * np.sqrt(dt) * z
            simulation_matrix[t, i] = simulation_matrix[t - 1, i] * np.exp(drift + diffusion)

    return simulation_matrix


def get_predict_fn():
    """
    Build and return a prediction function using the trained LSTM model.
    The function performs feature engineering, scaling, tensor reshape,
    prediction, and inverse transformation.
    """
    model, scaler = _load_lstm_assets()
    N_FEATURES = model.input_shape[2]

    def _predict_next(df_raw: pd.DataFrame, overrides: dict = None) -> tuple[float, float]:
        base_processed_df = prepare_daily_features(df_raw)
        df_work = base_processed_df.copy()
        if overrides:
            last_idx = df_work.index[-1]
            for col, val in overrides.items():
                if col in df_work.columns:
                    df_work.at[last_idx, col] = val
        X_current = base_processed_df.tail(SEQ_LEN).values

        if len(X_current) < SEQ_LEN:
            raise ValueError(
                f"Insufficient history. Requires {SEQ_LEN} days, found {len(X_current)}."
            )
        X_scaled = scaler.transform(X_current)
        X_tensor = X_scaled[np.newaxis, :, :]
        p_t1_scaled = model.predict(X_tensor, verbose=0)[0, 0]
        dummy_pred = np.zeros((1, N_FEATURES))
        dummy_pred[0, TARGET_IDX] = p_t1_scaled
        p_t1_pred_unscaled = scaler.inverse_transform(dummy_pred)[0, TARGET_IDX]
        p_t = float(df_raw["EURUSD"].dropna().iloc[-1])
        r_hat_unscaled = (p_t1_pred_unscaled / p_t) - 1
        return float(p_t1_pred_unscaled), float(r_hat_unscaled)

    return _predict_next


def render_prediction(df: pd.DataFrame, df_hist: pd.DataFrame) -> None:
    """
    Render the 'Prediction' page.
    Displays controls, executes the LSTM prediction, and plots a simple line graph
    with the annotation arrow for the j+1 prediction.
    """
    st.markdown(
        '<div class="fx-hero"><h1>📈 EUR/USD Prediction</h1>'
        "<p>Executing the LSTM model for pricing.</p>",
        unsafe_allow_html=True,
    )

    if df.empty:
        st.warning("No data available for analysis. Check CSV file loading.")
        return

    if "EURUSD" not in df.columns:
        if "USD_EUR" in df.columns:
            df = df.copy()
            df["EURUSD"] = 1.0 / pd.to_numeric(df["USD_EUR"], errors="coerce")
        else:
            st.error("Columns `EURUSD` or `USD_EUR` are required.")
            return

    if not MODEL_PATH.exists() or not SCALER_PATH.exists():
        st.error("Model/Scaler files not found. Ensure paths are correct.")
        return
    last = df.iloc[-1]
    v_cpi = float(last.get("US_CPI", 0.0))
    v_un = float(last.get("US_u", 0.0))
    v_fed = float(last.get("fed_ir", 0.0))

    with st.expander("Advanced Mode", expanded=False):
        c1, c2, c3 = st.columns(3)
        infl = c1.number_input(
            "US Inflation Rate",
            value=v_cpi if np.isfinite(v_cpi) else 0.0,
            step=0.1,
            format="%.2f",
            key="infl_input",
        )
        unem = c2.number_input(
            "US Unemployment Rate",
            value=v_un if np.isfinite(v_un) else 0.0,
            step=0.1,
            format="%.2f",
            key="unem_input",
        )
        rate = c3.number_input(
            "US Policy Rate",
            value=v_fed if np.isfinite(v_fed) else 0.0,
            step=0.1,
            format="%.2f",
            key="rate_input",
        )
    use_overrides = st.checkbox("Use these override values", value=False, key="override_checkbox")
    predict_fn = get_predict_fn()
    metrics = load_metrics()

    if metrics:
        st.markdown("### 📊 Model Performance (Test Set)")

        c1, c2, c3 = st.columns(3)
        c2.metric("MAE", f"{metrics['mae']:.6f}")
        c3.metric("RMSE", f"{metrics['rmse']:.6f}")
    else:
        st.info("Model performance metrics not found.")

    with st.expander("GBM simulation", expanded=False):
        horizon_h = st.slider(
            "Prediction horizon",
            2,
            4,
            6,
        )
        n_sims_gbm = st.number_input("simulation number", 2, 4)

    if st.button("Predict j+1", type="primary", use_container_width=True):

        def _predict():
            overrides = None
            if use_overrides:
                overrides = {"US_CPI": infl, "US_u": unem, "fed_ir": rate}
            return predict_fn(df, overrides=overrides)

        try:
            p_j1, r_hat = run_with_toast(
                _predict,
                message="Executing prediction…",
            )
        except ValueError as e:
            st.error(f"Prediction Error: {e}")
            return
        st.success(
            f"Predicted EUR/USD at j+1: **{p_j1:.5f}**  " f"(Δ ≈ {r_hat*100:.2f}% vs last price)"
        )

        hist_returns = df["EURUSD"].pct_change().dropna()
        sigma_daily = np.std(hist_returns)

        sim_results = simulate_gbm_from_lstm(
            last_actual_price=df["EURUSD"].iloc[-1],
            lstm_pred_t1=p_j1,
            mu=r_hat,
            sigma=sigma_daily,
            drift_window=60,
            n_days=horizon_h,
            n_sims=n_sims_gbm,
        )

        mean_path = np.mean(sim_results, axis=1)
        upper_95 = np.percentile(sim_results, 95, axis=1)
        lower_5 = np.percentile(sim_results, 5, axis=1)

        lookback = min(200, len(df_hist))
        df_chart = df_hist.iloc[-lookback:].copy()
        df_chart["Close"] = df_chart["EURUSD"].astype(float)

        required_ohl = ["Open", "High", "Low"]
        if not all(col in df_chart.columns for col in required_ohl):
            st.error(
                f"Required OHLC columns not found: {required_ohl}. Cannot display Candlestick."
            )
            return
        hist_x = df_chart.index
        last_date = df_chart.index[-1]
        freq = (
            df_chart.index.to_series().diff().dropna().mode().iloc[0]
            if len(df_chart.index) >= 2
            else pd.Timedelta(days=1)
        )
        j1 = last_date + freq
        fig = go.Figure()
        fig.add_trace(
            go.Candlestick(
                x=hist_x,
                open=df_chart["Open"].astype(float),
                high=df_chart["High"].astype(float),
                low=df_chart["Low"].astype(float),
                close=df_chart["Close"],
                name="EUR/USD Candlesticks",
                increasing_line_color="#00b894",
                decreasing_line_color="#d63031",
            )
        )

        fig.add_trace(
            go.Scatter(
                x=[j1],
                y=[p_j1],
                mode="markers",
                marker=dict(
                    size=12,
                    color="#f03e3e",
                    symbol="circle-open",
                    line=dict(width=2, color="#f03e3e"),
                ),
                name="Prediction j+1",
                hoverinfo="text",
                hovertext=f"Predicted: {p_j1:.5f}",
            )
        )

        fig.add_annotation(
            x=j1,
            y=p_j1,
            text=f"Prediction: {p_j1:.5f}",
            showarrow=True,
            font=dict(family="sans serif", size=12, color="#ffffff"),
            align="center",
            arrowhead=2,
            arrowsize=1,
            arrowwidth=2,
            arrowcolor="#f03e3e",
            ax=0,
            ay=-40,
            bgcolor="rgba(240, 62, 62, 0.8)",
            bordercolor="#c7c7c7",
            borderwidth=1,
            borderpad=4,
        )

        fig.update_layout(
            title="EUR/USD Observations (Candlesticks) and Prediction (j+1)",
            xaxis_title="Date",
            yaxis_title="Price",
            xaxis_rangeslider_visible=False,
            xaxis=dict(rangeslider=dict(visible=False)),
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
        st.markdown("### 🔮 **Probabilistic projection**")
        fig_gbm = go.Figure()
        future_dates = [j1 + freq * i for i in range(len(mean_path))]
        fig_gbm.add_trace(
            go.Scatter(
                x=future_dates + future_dates[::-1],
                y=list(upper_95) + list(lower_5)[::-1],
                fill="toself",
                fillcolor="rgba(240, 62, 62, 0.1)",
                line=dict(color="rgba(255,255,255,0)"),
                name="Confidence interval 90%",
                hoverinfo="skip",
            )
        )

        fig_gbm.add_trace(
            go.Scatter(
                x=future_dates,
                y=mean_path,
                mode="lines+markers",
                name="Most likely path",
                line=dict(color="#f03e3e", width=3, dash="dash"),
            )
        )

        fig_gbm.update_layout(
            title=f"EUR/USD projection over {horizon_h} days",
            xaxis_title="Date",
            yaxis_title="simulated price",
            height=400,
            template="plotly_dark",
        )

        st.plotly_chart(fig_gbm, use_container_width=True)

    else:
        st.info("Click **Predict j+1** to run the model on the latest data.")
