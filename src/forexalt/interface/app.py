import streamlit as st

from forexalt.config.paths import DATA_PROCESSED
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

INPUT_CSV_HISTORIQUE = DATA_PROCESSED / "data_for_model.csv"
INPUT_CSV_LIVE = DATA_PROCESSED / "df_live_data.csv"


def main() -> None:
    """
    Orchestrates the Streamlit application flow.
    """
    apply_global_style()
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
