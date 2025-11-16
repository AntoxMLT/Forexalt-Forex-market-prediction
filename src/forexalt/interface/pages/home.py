import base64
from pathlib import Path
from textwrap import dedent

import pandas as pd
import streamlit as st

from forexalt.interface.toast import run_with_toast
from forexalt.preprocessing.update_database import update_database
from forexalt.interface.data_loader import load_model_data


LOGO_PATH = Path("src/forexalt/interface/assets/logo.png")


def _fmt_date(d: pd.Timestamp | None) -> str:
    """Format a pandas Timestamp as ISO date string (YYYY-MM-DD)."""
    if d is None:
        return "—"
    try:
        return d.date().isoformat()
    except Exception:
        return str(d)


def _logo_html() -> str:
    """Return the logo <img> tag for the hero, or a fallback emoji."""
    if not LOGO_PATH.exists():
        return "🏠" 
    b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode()
    return (
        f"<img src='data:image/png;base64,{b64}' "
        f"class='fx-logo' alt='ForeXalt logo' />"
    )


def run_update_database() -> None:
    """
    Run the FRED & Eurostat update pipeline, then reload the main dataset.
    """

    def _run():
        update_database()
        load_model_data.clear()
        return load_model_data()

    df_new = run_with_toast(_run, message="Updating FRED & Eurostat data…")

    st.session_state["df_model"] = df_new
    st.success("Database successfully updated!")
    st.rerun()


def render_home(df: pd.DataFrame) -> None:
    """
    Render the Home page.
    """
    last_date = pd.to_datetime(df["date"].max()) if not df.empty else None
    st.markdown(
        f'<div class="fx-ribbon"><span class="fx-dot-ok"></span>'
        f'<strong>Data status:</strong>&nbsp;FX rates & macro data up to date'
        f' &nbsp; <span class="fx-chip">Last data: {_fmt_date(last_date)}</span>'
        f' <span class="fx-chip">Pages: Home · Rates · Prediction</span></div>',
        unsafe_allow_html=True,
    )

    logo_html = _logo_html()

    st.markdown(
        dedent(
            f"""
        <div class="fx-hero fx-hero-center">
          <div class="fx-hero-core">
            <div class="fx-hero-logo-wrapper">
              {logo_html}
            </div>
            
          </div>
        </div>
        """
        ),
        unsafe_allow_html=True,
    )


    obs = len(df) if not df.empty else 0
    dmin = _fmt_date(pd.to_datetime(df["date"].min()) if not df.empty else None)
    dmax = _fmt_date(pd.to_datetime(df["date"].max()) if not df.empty else None)

    st.markdown(
        dedent(
            f"""
        <div class="fx-stats">
          <div class="fx-card">
            <h3>Observations</h3>
            <div class="val">{obs:,}</div>
            <div class="hint">Rows in dataset</div>
          </div>
          <div class="fx-card">
            <h3>Date start</h3>
            <div class="val">{dmin}</div>
            <div class="hint">First record</div>
          </div>
          <div class="fx-card">
            <h3>Date end</h3>
            <div class="val">{dmax}</div>
            <div class="hint">Most recent</div>
          </div>
        </div>
        """
        ),
        unsafe_allow_html=True,
    )

    with st.expander("Data preview — last 3 months", expanded=False):
        if not df.empty:
            st.dataframe( df.sort_values("date", ascending=False).head(90),
            use_container_width=True,)

        else:
            st.info("No data available.")

    st.markdown('<div id="update-db"></div>', unsafe_allow_html=True)
    st.markdown("### Manual Database Update")
    st.caption(
        "Fetch new data (FRED & Eurostat), rebuild merged datasets, "
        "and refresh processed files."
    )
    if st.button("Update Database", type="primary", use_container_width=True):
        run_update_database()

    st.markdown(
        dedent(
            """
        <div class="fx-news">
          <div class="fx-news-item">
            <span class="fx-badge">New</span>
            Toast loader for long actions (Update DB & Prediction).
          </div>
          <div class="fx-news-item">
            <span class="fx-badge">UI</span>
            Compact bubble rail, premium hero, stat cards and quick actions.
          </div>
          <div class="fx-news-item">
            <span class="fx-badge">Fix</span>
            Disclaimer persistence across navigation with <code>?ok=1</code>.
          </div>
        </div>
        """
        ),
        unsafe_allow_html=True,
    )
