import streamlit as st
import pandas as pd
from forexalt.interface.data_loader import load_model_data
from forexalt.interface.disclaimer import show_disclaimer_once
from forexalt.interface.pages.home import render_home
from forexalt.interface.pages.prediction import render_prediction
from forexalt.interface.pages.rates import render_rates
from forexalt.interface.routing import qp_get
from forexalt.interface.style import apply_global_style, render_left_rail

PAGES = (
    {"key": "home", "label": "ForeXalt", "emoji": "🏠", "href": "?page=home"},
    {"key": "rates", "label": "Data Vizualisation", "emoji": "📊", "href": "?page=rates"},
    {"key": "pred", "label": "Prediction", "emoji": "📈", "href": "?page=pred"},
)
from forexalt.preprocessing.data_preprocessing import linear_data

# Imports internes du package

def main() -> None:
    apply_global_style()

PRIMARY = "#2A8C55"
BG = "#FFFFFF"
TEXT = "#1A1A1A"

st.markdown(
    """
<style>
section[data-testid="stSidebar"] > div{
  background:#2A8C55 !important;
  border-right:none !important;
}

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

section[data-testid="stSidebar"] .fx-pill.active > div > button{
  background:#FFFFFF !important;
  color:#2A8C55 !important;
  border:2px solid #2A8C55 !important;
}

section[data-testid="stSidebar"] hr{
  border-color:rgba(255,255,255,.25) !important;
}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------
# Data loading — simple, sans constantes inutiles
# ---------------------------------------------------------------------


@st.cache_data(show_spinner=False)
def load_model_data() -> pd.DataFrame:
    """
    Charge data/processed/data_for_model.csv.
    On suppose que l'app est lancée depuis la racine du projet.
    """
    csv_path = "data/processed/data_for_model.csv"

    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        st.error(
            f"`data_for_model.csv` not found at {csv_path}.\n\n"
            "Run the **Update Database** pipeline or check your project structure."
        )
        return pd.DataFrame()

    if "date" not in df.columns:
        st.error(f"`date` column not found in data_for_model.csv. Columns: {list(df.columns)}")
        return pd.DataFrame()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df


PAGES = ("Home", "Rates", "Prediction")
ICONS = {"Home": "🏠", "Rates": "📊", "Prediction": "📈"}


def _set_route(name: str):
    st.session_state["route"] = name


def sidebar_router() -> str:
    st.sidebar.image("src/forexalt/interface/assets/logo.png", use_container_width=True)

    st.sidebar.caption("Forex analytics")

    if "route" not in st.session_state:
        st.session_state["route"] = "Home"

    current = st.session_state["route"]

    st.sidebar.markdown(
        """
        <style>
          /* Fond + texte de toute la sidebar */
          [data-testid="stSidebar"] {
            background:#2A8C55 !important;
            border-right:none !important;
          }
          [data-testid="stSidebar"] h1,
          [data-testid="stSidebar"] h2,
          [data-testid="stSidebar"] h3,
          [data-testid="stSidebar"] p,
          [data-testid="stSidebar"] span,
          [data-testid="stSidebar"] svg,
          [data-testid="stSidebar"] svg path{
            color:#1A1A1A !important;
            fill:#FFFFFF !important;
          }
          [data-testid="stSidebar"] hr{
            border-color:rgba(255,255,255,.25) !important;
          }

          /* Boutons de navigation */
          .fx-pill > div > button {
            width: 100%;
            padding: .8rem 1rem;
            border-radius: 16px !important;
            border: 1px solid rgba(0,0,0,.08) !important;
            background:#FFFFFF !important;
            color:#1A1A1A !important;
            font-weight: 700;
          }
          .fx-pill > div > button:hover {
            filter:brightness(0.98);
          }
          .fx-pill.active > div > button {
            background:#FFFFFF !important;
            color:#2A8C55 !important;
            border:2px solid #2A8C55 !important;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )

    for name in PAGES:
        active = " active" if name == current else ""
        with st.sidebar.container():
            st.sidebar.markdown(f'<div class="fx-pill{active}">', unsafe_allow_html=True)
            st.sidebar.button(
                f"{ICONS[name]}  {name}",
                key=f"nav_{name}",
                width="stretch",
                on_click=_set_route,
                args=(name,),
            )
            st.sidebar.markdown("</div>", unsafe_allow_html=True)

    st.sidebar.divider()
    st.sidebar.caption("© ForeXalt — educational use only")

    return st.session_state["route"]


# ---------------------------------------------------------------------
# Disclaimer modal — reject => stop
# ---------------------------------------------------------------------
DISCLAIMER_TEXT = """
This application is strictly for **educational** and **research** purposes.
It **does not** constitute financial advice. Do **not** use it to make investment decisions.
Past performance is not indicative of future results.
"""


def show_disclaimer_once():
    if st.session_state.get("accepted_disclaimer", None) is not None:
        return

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
        try:
            dialog = st.dialog("Disclaimer", width="large")
        except Exception:
            dialog = st.experimental_dialog("Disclaimer")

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

        _dlg()
    except Exception:
        _inline()


# ---------------------------------------------------------------------
# Page: Home
# ---------------------------------------------------------------------
def run_update_database():
    """Run the update_database module and display logs in Streamlit."""
    with st.spinner("Updating FRED and Eurostat databases... This may take a few minutes"):
        try:
            # On lance le module, pas un chemin .py
            result = subprocess.run(
                [sys.executable, "-m", "forexalt.preprocessing.update_database"],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                st.success("Database successfully updated!")
                st.code(result.stdout, language="bash")
            else:
                st.error("An error occurred during the update.")
                st.code(result.stderr or result.stdout, language="bash")

        except Exception as e:
            st.error(f"Unexpected error: {e}")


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

    if not df.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("Observations", len(df))
        c2.metric("Date start", f"{df['date'].min().date()}")
        c3.metric("Date end", f"{df['date'].max().date()}")

        with st.expander("Data preview last 3 months"):
            st.dataframe(df.tail(90), width="stretch")

    st.divider()
    st.subheader("Manual Database Update")

    st.caption(
        "Click the button below to fetch new data from FRED and Eurostat, "
        "rebuild all merged datasets, and refresh the processed files."
    )

    if st.button("Update Database", type="primary", use_container_width=True):
        run_update_database()

    st.divider()
    st.markdown(
        """
        **Disclaimer (Important)**
        This application provides **educational** and **research-oriented** forecasts.
        It **does not** constitute financial advice and should **not** be used as a basis for investment decisions.
        Past performance is not indicative of future results.
        """
    )


# ---------------------------------------------------------------------
# Page: Rates
# ---------------------------------------------------------------------
def render_rates(df: pd.DataFrame):
    st.title("📊 Exchange Rate (EUR/USD)")

    if df.empty:
        st.warning("No data available.")
        return

    min_d = df["date"].min().to_pydatetime()
    max_d = df["date"].max().to_pydatetime()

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

    mask = (df["date"] >= d1) & (df["date"] <= d2)
    subset = df.loc[mask, ["date", "EURUSD"]].dropna()

    fig = plot_exchange_rate(subset, "EURUSD", ma_window=30)

    ymin, ymax = float(subset["EURUSD"].min()), float(subset["EURUSD"].max())
    span = max(ymax - ymin, 1e-6)
    fig.update_layout(height=650, margin=dict(l=40, r=20, t=90, b=60))
    fig.update_yaxes(range=[ymin - 0.02 * span, ymax + 0.10 * span], automargin=True)
    for tr in getattr(fig, "data", []):
        if getattr(tr, "type", "") == "scatter":
            tr.update(cliponaxis=False)

    st.markdown(
        """
**What this shows — EUR/USD**
- Price of **1 euro in US dollars** over the selected period.
- The dotted line is the **30-day moving average**.
- **Min/Max** markers are computed on the visible window.
        """
    )
    st.plotly_chart(fig, width="stretch")

    col1, col2 = st.columns(2)
    H = 380

    with col1:
        dfu = df.loc[mask, ["date", "US_u"]].dropna()
        fig_u = plot_macro_group(dfu, ["US_u"], "US Unemployment Rate")
        fig_u.update_layout(
            height=H,
            margin=dict(l=40, r=20, t=60, b=50),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )

        st.plotly_chart(fig_u, width="stretch")

    with col2:
        df_sp = df.loc[mask, ["date", "US_TY10", "EU_TY10"]].dropna()
        fig_sp = plot_stationary_spread(df_sp, us_col="US_TY10", eu_col="EU_TY10", ma_window=200)
        fig_sp.update_layout(
            height=H,
            margin=dict(l=40, r=20, t=60, b=50),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )

        st.plotly_chart(fig_sp, width="stretch")


# ---------------------------------------------------------------------
# Page: Prediction
# ---------------------------------------------------------------------


@st.cache_resource(show_spinner=False)
def _load_pipeline():
    """Charge linear_model.pkl depuis le package forexalt.models."""
    model_bytes = files("forexalt.models").joinpath("linear_model_v1.pkl").read_bytes()
    return pickle.loads(model_bytes)


def get_predict_fn():
    """Renvoie une fonction predict(df_raw)->(p_t1, r_hat) basée sur linear_model.pkl."""
    pipe = _load_pipeline()
    feat_names = pipe.named_steps["preprocessor"].transformers_[0][2]

    def _predict_next(df_raw: pd.DataFrame) -> tuple[float, float]:
        base = linear_data(df_raw)
        X = pd.DataFrame(index=base.index)
        for col in feat_names:
            if col.endswith("_change"):
                base_name = col[:-7]
                X[col] = base[base_name].diff(1)
            else:
                X[col] = base[col]
        X = X.dropna()

        r_hat = float(pipe.predict(X.iloc[[-1]])[0])
        p_t = float(df_raw["EURUSD"].dropna().iloc[-1])
        p_t1 = p_t * (1.0 + r_hat)
        return p_t1, r_hat

    return _predict_next


def render_prediction(df: pd.DataFrame):
    st.title("📈 Prediction ")
    st.caption("The model predicts the next period’s EUR/USD level from monthly features.")

    if df.empty:
        st.warning("No data available.")
        return

    if "EURUSD" not in df.columns:
        if "USD_EUR" in df.columns:
            df = df.copy()
            df["EURUSD"] = 1.0 / pd.to_numeric(df["USD_EUR"], errors="coerce")
        else:
            st.error("Columns `EURUSD` or `USD_EUR` required.")
            return

    last = df.iloc[-1]
    v_cpi = float(last["US_CPI"])
    v_un = float(last["US_u"])
    v_fed = float(last["fed_ir"])

    with st.expander("Advanced mode", expanded=False):
        c1, c2, c3 = st.columns(3)
        infl = c1.number_input(
            "Percent US Inflation (US_CPI)", value=v_cpi, step=0.1, format="%.2f"
        )
        unem = c2.number_input(
            "Percent US Unemployment (US_u)", value=v_un, step=0.1, format="%.2f"
        )
        rate = c3.number_input(
            "Percent US Policy Rate (fed_ir)", value=v_fed, step=0.1, format="%.2f"
        )
    use_overrides = st.checkbox(
        "Use these overrides",
        value=False,
        help="Apply the values above to the last row before prediction.",
    )

    predict_fn = get_predict_fn()
    if st.button("Predict", type="primary", width="stretch"):
        df_use = df.copy()

        if use_overrides:
            idx = df_use.index[-1]
            df_use.at[idx, "US_CPI"] = infl
            df_use.at[idx, "US_u"] = unem
            df_use.at[idx, "fed_ir"] = rate

        p_t1, r_hat = predict_fn(df_use)
        st.success(f"Predicted EUR/USD at t+1: **{p_t1:.5f}**  (Δ ≈ {r_hat*100:.2f}% vs last)")
        lookback = min(200, len(df_use))
        hist_x = df_use["date"].iloc[-lookback:]
        hist_y = df_use["EURUSD"].astype(float).iloc[-lookback:]
        last_date = pd.to_datetime(df_use["date"].iloc[-1])
        if len(df_use["date"]) >= 2:
            freq = df_use["date"].diff().dropna().mode().iloc[0]
        else:
            freq = pd.Timedelta(days=1)
        t1 = last_date + freq

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist_x, y=hist_y, mode="lines", name="EUR/USD"))
        fig.add_trace(go.Scatter(x=[t1], y=[p_t1], mode="markers", name="Prediction t+1"))
        fig.update_layout(
            title="EUR/USD — Last observations & next (t+1) prediction",
            xaxis_title="Date",
            yaxis_title="EUR/USD",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=520,
            margin=dict(l=40, r=20, t=60, b=40),
        )
        st.plotly_chart(fig, width="stretch")

    else:
        st.info("Click **Predict t+1** to run the model (.pkl) on the latest data.")


# ---------------------------------------------------------------------
# Main flow
# ---------------------------------------------------------------------
def main():
    show_disclaimer_once()
    if st.session_state.get("accepted_disclaimer") is False:
        st.stop()

    page = qp_get("page", "home")
    render_left_rail(PAGES, active=page)

    if "df_model" not in st.session_state:
        st.session_state["df_model"] = load_model_data()

    df = st.session_state["df_model"]

    if page == "home":
        render_home(df)
    elif page == "rates":
        render_rates(df)
    elif page == "pred":
        render_prediction(df)
    else:
        st.title("Page not found")
        st.info("Select a page from the left bar.")


if __name__ == "__main__":
    main()
