import streamlit as st

from forexalt.config.paths import DATA_PROCESSED
from forexalt.interface.assets.export_utlis import FIG_STORE_KEY, TEXT_STORE_KEY
from forexalt.interface.data_loader import load_model_data
from forexalt.interface.disclaimer import show_disclaimer_once
from forexalt.interface.pages.export_pdf import render_export_pdf
from forexalt.interface.pages.home import render_home
from forexalt.interface.pages.news_tab import render_news_tab
from forexalt.interface.pages.prediction import render_prediction, load_historical_data
from forexalt.interface.pages.rates import render_rates
from forexalt.interface.routing import qp_get
from forexalt.interface.style import apply_global_style, render_left_rail

PAGES = (
    {"key": "home", "label": "ForeXalt", "emoji": "🏠", "href": "?page=home"},
    {"key": "rates", "label": "Data Vizualisation", "emoji": "📊", "href": "?page=rates"},
    {"key": "pred", "label": "Prediction", "emoji": "📈", "href": "?page=pred"},
    {"key": "export", "label": "Export PDF", "emoji": "📄", "href": "?page=export"},
    {"key": "export", "label": "News", "emoji": "📰", "href": "?page=news"},
)


INPUT_CSV_HISTORIQUE = DATA_PROCESSED / "data_for_model.csv"
INPUT_CSV_LIVE = DATA_PROCESSED / "df_live_data.csv"


def main() -> None:
    """
    Orchestrates the Streamlit application flow.
    """
    saved_figs = st.session_state.get(FIG_STORE_KEY)
    saved_text = st.session_state.get(TEXT_STORE_KEY)

    apply_global_style()
    show_disclaimer_once()
    if st.session_state.get("accepted_disclaimer") is False:
        st.stop()

    if saved_figs is not None and FIG_STORE_KEY not in st.session_state:
        st.session_state[FIG_STORE_KEY] = saved_figs
    if saved_text is not None and TEXT_STORE_KEY not in st.session_state:
        st.session_state[TEXT_STORE_KEY] = saved_text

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
        df_h = load_historical_data()
        render_prediction(df, df_h)
    elif page == "export":
        render_export_pdf(df)
    elif page == "news":
        render_news_tab()
    else:
        st.title("Page not found")
        st.info("Select a page from the left bar.")


if __name__ == "__main__":
    main()
