import logging
from typing import List, Dict, Any

import requests
import streamlit as st

logger = logging.getLogger(__name__)


def get_news(
    query: str,
    language: str = "fr",
    page_size: int = 10,
    sort_by: str = "publishedAt",
) -> List[Dict[str, Any]]:
    """
    Call NewsAPI to fetch news articles related to a given query.

    Parameters
    ----------
    query : str
        Search query (e.g. "taux de chômage France", "taux de change EUR USD").
    language : str, optional
        Language of the articles ("fr", "en", ...). Default is "fr".
    page_size : int, optional
        Maximum number of articles to return (NewsAPI max: 100). Default is 10.
    sort_by : str, optional
        Sorting of results ("relevancy", "popularity", "publishedAt").
        Default is "publishedAt".

    Returns
    -------
    List[Dict[str, Any]]
        A list of article dictionaries in the NewsAPI "everything" format.
        Each dict typically contains keys like: "title", "url", "source",
        "description", "content", "publishedAt", etc.

    Raises
    ------
    RuntimeError
        If the API key is missing, the HTTP request fails, or NewsAPI
        returns an error status.
    """
    api_key = st.secrets.get("NEWSAPI_KEY")
    if not api_key:
        raise RuntimeError("Missing NEWSAPI_KEY in st.secrets.")

    base_url = "https://newsapi.org/v2/everything"

    params = {
        "q": query,
        "language": language,
        "sortBy": sort_by,
        "pageSize": page_size,
        "apiKey": api_key,
    }

    try:
        response = requests.get(base_url, params=params, timeout=6)
    except requests.RequestException as exc:
        logger.exception("Network error when calling NewsAPI")
        raise RuntimeError(f"Network error while calling NewsAPI: {exc}") from exc

    if response.status_code != 200:
        logger.error("NewsAPI HTTP error %s: %s", response.status_code, response.text[:300])
        raise RuntimeError(
            f"NewsAPI HTTP error {response.status_code}: {response.text[:200]}"
        )

    try:
        data = response.json()
    except ValueError as exc:
        logger.exception("Invalid JSON response from NewsAPI")
        raise RuntimeError("Invalid JSON response from NewsAPI.") from exc

    if data.get("status") != "ok":
        code = data.get("code", "unknown_error")
        msg = data.get("message", "No message provided")
        logger.error("NewsAPI returned error status: %s - %s", code, msg)
        raise RuntimeError(f"NewsAPI error: {code} - {msg}")

    articles = data.get("articles", []) or []
    return articles
