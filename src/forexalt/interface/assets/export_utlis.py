import plotly.graph_objects as go
import streamlit as st
from typing import Dict, List, Tuple

FIG_STORE_KEY = "export_figures"
TEXT_STORE_KEY = "export_text_lines"

_GLOBAL_FIG_STORE: Dict[str, dict] = {}
_GLOBAL_TEXT_LINES: List[str] = []


def register_figure(fig_id: str, title: str, fig: go.Figure) -> None:
    """
    Register a chart for later PDF export.

    The chart is stored both:
    - in a global in-memory store (shared across sessions),
    - and in the current Streamlit session_state.
    """
    _GLOBAL_FIG_STORE[fig_id] = {"title": title, "fig": fig}

    store: Dict[str, dict] = st.session_state.get(FIG_STORE_KEY, {})
    store[fig_id] = {"title": title, "fig": fig}
    st.session_state[FIG_STORE_KEY] = store


def register_text_line(line: str) -> None:
    """
    Register a text line to include in the PDF (e.g. metrics, summary).
    Stored both globally and in the current session_state.
    """
    _GLOBAL_TEXT_LINES.append(line)

    lines = st.session_state.get(TEXT_STORE_KEY, [])
    lines.append(line)
    st.session_state[TEXT_STORE_KEY] = lines


def get_export_data() -> Tuple[Dict[str, dict], List[str]]:
    """
    Retrieve export data:
    - First try to read from session_state.
    - If nothing is found (e.g. another session), fall back to the global store.
    """
    figs = st.session_state.get(FIG_STORE_KEY) or _GLOBAL_FIG_STORE
    text = st.session_state.get(TEXT_STORE_KEY) or _GLOBAL_TEXT_LINES
    return figs, text
