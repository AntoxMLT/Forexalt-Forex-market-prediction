import streamlit as st
from forexalt.interface.assets.news import get_news  

# Optional: predefined topics
PREDEFINED_TOPICS = [
    "Unemployment rate",
    "Unemployment rate France",
    "Unemployment rate USA",
    "Exchange rate EUR USD",
    "Inflation EU",
    "Inflation US",
    "Monetary policy",
]


def render_news_tab() -> None:
    """
    Render the 'News' tab (macro & FX articles).

    This function is UI-only:
    - builds the query string
    - calls get_news(query=..., language=..., page_size=...)
    - displays the returned articles
    """
    st.markdown(
        "<h1 style='font-family:-apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto;'>"
        "Macro & Forex News – Press Articles"
        "</h1>",
        unsafe_allow_html=True,
    )

    st.caption(
        "Select a preset topic or type a custom query to retrieve the "
        "latest articles (NewsAPI)."
    )

    # --- Topic choice / free query input ---
    col_topic, col_query, col_lang = st.columns([2, 3, 1])

    with col_topic:
        topic = st.selectbox(
            "Quick topic",
            options=PREDEFINED_TOPICS,
            index=0,
        )

    with col_query:
        free_query = st.text_input(
            "Custom search",
            value="",
            placeholder="Examples: 'US unemployment rate', 'EUR CHF exchange rate'...",
        )

    with col_lang:
        language = st.selectbox(
            "Language",
            options=["en", "fr"],
            index=0,
            help="Language of the articles returned by the API.",
        )

    # Final query logic: free text has priority
    query = free_query.strip() or topic

    st.markdown("---")

    # --- Button to trigger the search ---
    if st.button("Search articles", type="primary"):
        if not query:
            st.warning("Please enter a topic or select a preset one.")
            return

        with st.spinner(f"Fetching articles for: \"{query}\""):
            try:
                # ⬇️ External function, implemented in forexalt.interface.assets
                articles = get_news(query=query, language=language, page_size=10)
            except Exception as exc:
                st.error(f"Error while calling the news API: {exc}")
                return

        if not articles:
            st.info("No articles found for this query (or empty API response).")
            return

        # --- Display articles ---
        for art in articles:
            title = art.get("title", "Untitled")
            url = art.get("url")
            source = (art.get("source") or {}).get("name", "")
            published = (art.get("publishedAt") or "")[:10]
            description = art.get("description") or ""
            content = art.get("content") or ""

            st.markdown(f"### [{title}]({url})")

            meta_bits = []
            if source:
                meta_bits.append(source)
            if published:
                meta_bits.append(published)
            if meta_bits:
                st.caption(" · ".join(meta_bits))

            if description:
                st.write(description)
            elif content:
                st.write(content)

            st.write("---")
    else:
        st.info(
            "Select a preset topic or type a search query, then click "
            "**Search articles**."
        )
