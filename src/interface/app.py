# app.py — ForeXalt (single-file multipage, optimized)
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# -----------------------------------------------------------------------------
# App config
# -----------------------------------------------------------------------------
st.set_page_config(page_title="ForeXalt", page_icon="💹", layout="wide", initial_sidebar_state="expanded")

# ---- ForeXalt CSS (sidebar verte + boutons blancs) --------------------------
PRIMARY = "#2A8C55"         # vert ForeXalt
BG = "#FFFFFF"              # fond page
PANEL = "#F5F6F8"           # panneaux/expanders
TEXT = "#1A1A1A"            # texte

# --- Only change the SIDEBAR color (keep nav buttons white) ---
st.markdown("""
<style>
/* Sidebar container = vert ForeXalt */
section[data-testid="stSidebar"] > div{
  background:#2A8C55 !important;
  border-right:none !important;
}

/* Texte/icônes par défaut dans la sidebar = blanc */
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] svg,
section[data-testid="stSidebar"] svg path{
  color: #1A1A1A !important;
  fill:#FFFFFF !important;
}

/* >>> NE PAS TOUCHER AUX BOUTONS DE NAV (ils restent blancs) <<< */
section[data-testid="stSidebar"] .fx-pill > div > button{
  background:#FFFFFF !important;
  color:#1A1A1A !important;
  border:1px solid rgba(0,0,0,.08) !important;
  border-radius:16px !important;
  padding:.85rem 1rem !important;
}
section[data-testid="stSidebar"] .fx-pill > div > button:hover{
  filter:brightness(0.98);
}

/* Actif : blanc + contour vert + texte vert (pas de fond vert) */
section[data-testid="stSidebar"] .fx-pill.active > div > button{
  background:#FFFFFF !important;
  color:#2A8C55 !important;
  border:2px solid #2A8C55 !important;
}

/* (optionnel) séparateur plus discret en blanc */
section[data-testid="stSidebar"] hr{
  border-color:rgba(255,255,255,.25) !important;
            

            
}
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Data loading — cached with file mtime as cache key so it refreshes when CSV updates
# -----------------------------------------------------------------------------
from typing import Optional


DATA_CANDIDATES = [
    Path(__file__).resolve().parents[2] / "data" / "processed" / "data_for_model.csv",

]

def _pick_data_path() -> Optional[Path]:
    for p in DATA_CANDIDATES:
        if p.exists():
            return p
    return None

def _data_mtime_key(p: Optional[Path]) -> float:
    try:
        return p.stat().st_mtime if p else -1.0
    except FileNotFoundError:
        return -1.0

@st.cache_data(show_spinner=False)
def load_model_data(path: Optional[Path], mtime_key: float) -> pd.DataFrame:
    """Load and prepare model data. Cache invalidates when file mtime changes."""
    if not path or mtime_key < 0:
        return pd.DataFrame()
    df = pd.read_csv(path)
    if "date" not in df.columns:
        # Aide au debug si la colonne date porte un autre nom
        st.error(f"`date` column not found in {path.name}. Columns: {list(df.columns)}")
        return pd.DataFrame()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    # Ensure USD_EUR exists (fallback from EURUSD)
    if "USD_EUR" not in df.columns and "EURUSD" in df.columns:
        df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")

    if "USD_EUR" not in df.columns:
        st.warning(f"`USD_EUR` not found in {path.name}. "
                   f"Available columns: {list(df.columns)[:20]}…")
    return df


PAGES = ("Home", "Rates", "Prediction")
ICONS = {"Home": "🏠", "Rates": "📊", "Prediction": "📈"}

def _set_route(name: str):
    st.session_state["route"] = name

def sidebar_router() -> str:
    st.sidebar.image(str(Path(__file__).resolve().parents[0] / "assets" / "logo.png"), width="stretch")  # Streamlit récent
    st.sidebar.caption("Forex analytics")

    # Valeur par défaut
    if "route" not in st.session_state:
        st.session_state["route"] = "Home"

    current = st.session_state["route"]

    # Styles pills
    st.sidebar.markdown(
        """
        <style>
          .fx-pill > div > button {
            width: 100%;
            padding: .8rem 1rem;
            border-radius: 16px !important;
            border: 1px solid rgba(255,255,255,.12);
            background: #1f2937;
            color: #e5e7eb;
            font-weight: 700;
          }
          .fx-pill > div > button:hover { background: #273244; }
          .fx-pill.active > div > button {
            background: #6d28d9 !important;
            border-color: #6d28d9 !important;
            color: #fff !important;
          }
        </style>
        """,
        unsafe_allow_html=True
    )

    for name in PAGES:
        active = " active" if name == current else ""
        with st.sidebar.container():
            st.sidebar.markdown(f'<div class="fx-pill{active}">', unsafe_allow_html=True)
            st.sidebar.button(f"{ICONS[name]}  {name}",
                              key=f"nav_{name}",
                              width="stretch",
                              on_click=_set_route,
                              args=(name,))
            st.sidebar.markdown("</div>", unsafe_allow_html=True)

    st.sidebar.divider()
    st.sidebar.caption("© ForeXalt — educational use only")
    
    return st.session_state["route"]

# -----------------------------------------------------------------------------
# Disclaimer modal — reject => stop
# -----------------------------------------------------------------------------
DISCLAIMER_TEXT = """
This application is strictly for **educational** and **research** purposes.
It **does not** constitute financial advice. Do **not** use it to make investment decisions.
Past performance is not indicative of future results.
"""

def show_disclaimer_once():
    if st.session_state.get("accepted_disclaimer", None) is not None:
        return

    # Dialog (fall back to inline if dialog API not available)
    def _inline():
        st.warning(DISCLAIMER_TEXT)
        c1, c2 = st.columns(2)
        with c1:
            if st.button("I Accept", type="primary"):
                st.session_state["accepted_disclaimer"] = True
        with c2:
            if st.button("I Decline", type="secondary"):
                st.session_state["accepted_disclaimer"] = False
                st.error("You declined the disclaimer. Closing the session.")
                st.stop()

    try:
        # Streamlit ≥ 1.29 had experimental_dialog; ≥1.33 has st.dialog
        try:
            dialog = st.dialog("Disclaimer", width="large")  # type: ignore[attr-defined]
        except Exception:
            dialog = st.experimental_dialog("Disclaimer")  # type: ignore[attr-defined]

        @dialog
        def _dlg():
            st.markdown(DISCLAIMER_TEXT)
            c1, c2 = st.columns(2)
            with c1:
                if st.button("I Accept", type="primary", use_container_width=True):
                    st.session_state["accepted_disclaimer"] = True
                    st.rerun()
            with c2:
                if st.button("I Decline", use_container_width=True):
                    st.session_state["accepted_disclaimer"] = False
                    st.rerun()

        _dlg()  # open the dialog
    except Exception:
        # If dialog fails for the user's version, use inline variant
        _inline()

# -----------------------------------------------------------------------------
# Page: Home
# -----------------------------------------------------------------------------
def render_home(df: pd.DataFrame):
    st.markdown('<h1 class="fx-title">Welcome to ForeXalt</h1>', unsafe_allow_html=True)
    st.caption("Manage the project, visualize exchange rates, and run a **t→t+1** prediction.")

    st.divider()
    st.subheader("Project at a glance")
    st.markdown(
        """
        - **Data**: `data_for_model.csv` (auto-refreshes when the file updates)
        - **Pages**: Home · Rates · Prediction
        - **Pipeline daily refresh**: integrates new macro variables when available
        """
    )

    if df is not None and not df.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("Observations", len(df))
        c2.metric("Date start", f"{df['date'].min().date()}")
        c3.metric("Date end", f"{df['date'].max().date()}")

        with st.expander("Data preview (first 10 rows)"):
            st.dataframe(df.head(10),width="stretch")

    st.divider()
    st.markdown(
        """
        **Disclaimer (Important)**  
        This application provides **educational** and **research-oriented** forecasts.  
        It **does not** constitute financial advice and should **not** be used as a basis for investment decisions.  
        Past performance is not indicative of future results.
        """
    )

# -----------------------------------------------------------------------------
# Page: Rates
# -----------------------------------------------------------------------------
from datetime import timedelta
import plotly.graph_objects as go
import pandas as pd
import streamlit as st

def _resolve_spread(df: pd.DataFrame):
    """Retourne (serie_spread, label) ou (None, None) selon colonnes dispo."""
    if "T10Y2Y" in df.columns:
        return df["T10Y2Y"], "T10Y2Y (10Y−2Y)"
    if "T10Y3M" in df.columns:
        return df["T10Y3M"], "T10Y3M (10Y−3M)"
    if "T10YFF" in df.columns:
        return df["T10YFF"], "T10YFF (10Y−FedFunds)"
    if {"DGS10","DGS2"}.issubset(df.columns):
        return df["DGS10"] - df["DGS2"], "DGS10 − DGS2"
    if {"GS10","GS2"}.issubset(df.columns):
        return df["GS10"] - df["GS2"], "GS10 − GS2"
    return None, None

def render_rates(df: pd.DataFrame):
    st.title("📊 Exchange Rate (USD/EUR)")

    if df.empty:
        st.warning("No data available.")
        return

    # Ensure USD_EUR
    if "USD_EUR" not in df.columns:
        if "EURUSD" in df.columns:
            df = df.copy()
            df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")
        else:
            st.error("Column `USD_EUR` or `EURUSD` is required.")
            return

    min_d = df["date"].min().to_pydatetime()
    max_d = df["date"].max().to_pydatetime()

    # --- Slider live (pas de bouton Apply)
    default_range = st.session_state.get("rates_period", (min_d, max_d))
    d1, d2 = st.slider(
        "Select period:",
        min_value=min_d,
        max_value=max_d,
        value=default_range,
        step=timedelta(days=1),
        format="YYYY-MM-DD",
        key="rates_slider",
    )
    if (d1, d2) != default_range:
        st.session_state["rates_period"] = (d1, d2)

    # Subset commun
    mask = (df["date"] >= d1) & (df["date"] <= d2)
    subset = df.loc[mask, ["date", "USD_EUR"]].dropna()

    # --- 1) Taux de change (ta fonction)
    try:
        from src.analysis.trend_plot import plot_exchange_rate
        fig = plot_exchange_rate(subset, "USD_EUR", ma_window=30)

        # anti-coupe des labels min/max
        ymin, ymax = float(subset["USD_EUR"].min()), float(subset["USD_EUR"].max())
        span = max(ymax - ymin, 1e-6)
        fig.update_layout(height=650, margin=dict(l=40, r=20, t=90, b=60))
        fig.update_yaxes(range=[ymin - 0.02*span, ymax + 0.10*span], automargin=True)
        for tr in getattr(fig, "data", []):
            if getattr(tr, "type", "") == "scatter":
                tr.update(cliponaxis=False)
    except Exception as e:
        st.warning(f"plot_exchange_rate unavailable ({e}). Using a basic line plot.")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=subset["date"], y=subset["USD_EUR"], mode="lines", name="USD_EUR"))
        fig.update_layout(
            title="USD/EUR — Trend",
            xaxis_title="Date", yaxis_title="USD/EUR",
            height=650, margin=dict(l=40, r=20, t=90, b=60),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )

    st.plotly_chart(fig, width="stretch")

    # --- 2) Colonne gauche : UNRATE (taux de chômage US)
    col1, col2 = st.columns(2)
    with col1:
        if "US_u" in df.columns:
            try:
                from src.analysis.trend_plot import plot_macro_group, COMMON_LAYOUT
                dfu = df.loc[mask, ["date", "US_u"]].dropna()
                fig_u = plot_macro_group(dfu, ["US_u"], "US Unemployment Rate (US_u)")
                fig_u.update_layout(height=360, margin=dict(l=40, r=20, t=60, b=50))
            except Exception:
                dfu = df.loc[mask, ["date", "US_u"]].dropna()
                fig_u = go.Figure()
                fig_u.add_trace(go.Scatter(x=dfu["date"], y=dfu["US_u"], mode="lines", name="US_u"))
                fig_u.update_layout(title="US Unemployment Rate (US_u)", xaxis_title="Date", yaxis_title="Percent",
                                    height=360, margin=dict(l=40, r=20, t=60, b=50))
            st.plotly_chart(fig_u, width="stretch")
        else:
            st.info("US_u not found in data.")

    # --- 3) Colonne droite : Spread de taux stationnaire (Δ spread)
        
    # --- 3) Colonne droite : Stationary 10Y spread (US_TY10 − EU_TY10)
    with col2:
        from src.analysis.trend_plot import plot_stationary_spread

        df_sp = df.loc[mask, ["date", "US_TY10", "EU_TY10"]].dropna()
        fig_sp = plot_stationary_spread(
            df_sp, us_col="US_TY10", eu_col="EU_TY10", ma_window=200
    )
    fig_sp.update_layout(height=360, margin=dict(l=40, r=20, t=60, b=50))
    st.plotly_chart(fig_sp, width="stretch")



# -----------------------------------------------------------------------------
# Page: Prediction
# -----------------------------------------------------------------------------
def _demo_predict_next(price_t: float, infl, unem, rate) -> float:
    w_infl, w_unem, w_rate = -0.05, 0.03, -0.04
    drift = 1.0 + 0.0005 + 0.0002 * (
        (w_infl * (0 if infl is None else infl)) +
        (w_unem * (0 if unem is None else unem)) +
        (w_rate * (0 if rate is None else rate))
    )
    return float(price_t * drift)

def render_prediction(df: pd.DataFrame):
    st.title("📈 Prediction (t ➜ t+1)")
    st.markdown(
        """
        This page uses the **latest observation (t)** from the pipeline as **inputs** to predict **t+1**.
        You can **keep pipeline macro values** or **override** them manually.
        """
    )

    if df.empty:
        st.warning("No data available.")
        return

    # Ensure USD_EUR for display
    if "USD_EUR" not in df.columns and "EURUSD" in df.columns:
        df = df.copy()
        df["USD_EUR"] = 1.0 / pd.to_numeric(df["EURUSD"], errors="coerce")
    if "USD_EUR" not in df.columns:
        st.error("Neither `USD_EUR` nor `EURUSD` is available.")
        return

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
        infl = c1.number_input("US Inflation (CPI)", value=float(infl_pipeline) if infl_pipeline is not None else 3.0, step=0.1)
        unem = c2.number_input("US Unemployment (UNRATE)", value=float(unem_pipeline) if unem_pipeline is not None else 4.0, step=0.1)
        rate = c3.number_input("US Interest Rate (FEDFUNDS)", value=float(rate_pipeline) if rate_pipeline is not None else 5.0, step=0.1)

    colA, colB = st.columns(2)
    simulate_path = colA.checkbox("Simulate a path (demo)", value=False, help="Demo visual. Production will return only t+1.")
    H = int(colB.slider("Simulation horizon (if enabled)", 5, 60, 20))

    predict_fn = get_predict_fn()  # plug your real model later

    if st.button("Predict t+1", type="primary",width="stretch"):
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
        st.plotly_chart(fig,width="stretch")

        st.success(f"Predicted value at t+1: **{p_t1:.5f}** (USD/EUR)")
    else:
        st.info("Click **Predict t+1** to use the latest pipeline observation (t).")

# -----------------------------------------------------------------------------
# Main flow
# -----------------------------------------------------------------------------
def main():
    # 1) Disclaimer first-run gate
    show_disclaimer_once()
    if st.session_state.get("accepted_disclaimer") is False:
        st.stop()

    # 2) Sidebar navigation
    route = sidebar_router()

    # 3) Lazy-load data (only once per session; auto-refresh when CSV changes)
        # 3) Lazy-load data (only once per session; auto-refresh when CSV changes)
    df = None
    if route in ("Home", "Rates", "Prediction"):
        data_path = _pick_data_path()
        if not data_path:
            st.error("No dataset found in data/processed/. "
                     "Expected one of: data_for_model.csv")
            df = pd.DataFrame()
        else:
            with st.spinner(f"Loading data from {data_path.name}…"):
                df = load_model_data(data_path, _data_mtime_key(data_path))


    # 4) Route to page
    if route == "Home":
        render_home(df if df is not None else pd.DataFrame())
    elif route == "Rates":
        render_rates(df if df is not None else pd.DataFrame())
    elif route == "Prediction":
        render_prediction(df if df is not None else pd.DataFrame())
    else:
        st.error("Unknown page.")

if __name__ == "__main__":
    main()
