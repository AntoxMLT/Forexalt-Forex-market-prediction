import plotly.graph_objects as go
import streamlit as st
import pytest

from forexalt.interface.assets.export_utlis import (
    register_figure,
    register_text_line,
    get_export_data,
    _GLOBAL_FIG_STORE,
    _GLOBAL_TEXT_LINES,
    FIG_STORE_KEY,
    TEXT_STORE_KEY
)


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    """
    Reset global stores & mock Streamlit session_state before each test.
    """
    _GLOBAL_FIG_STORE.clear()
    _GLOBAL_TEXT_LINES.clear()

    fake_state = {}
    monkeypatch.setattr(st, "session_state", fake_state)

    yield


def test_register_figure_stores_correctly():
    fig = go.Figure()
    register_figure("fig1", "Test Chart", fig)

    assert "fig1" in _GLOBAL_FIG_STORE
    assert _GLOBAL_FIG_STORE["fig1"]["title"] == "Test Chart"
    assert _GLOBAL_FIG_STORE["fig1"]["fig"] is fig

    assert FIG_STORE_KEY in st.session_state
    assert "fig1" in st.session_state[FIG_STORE_KEY]
    assert st.session_state[FIG_STORE_KEY]["fig1"]["title"] == "Test Chart"


def test_register_text_line_stores_correctly():
    register_text_line("Metric: 95%")

    assert len(_GLOBAL_TEXT_LINES) == 1
    assert "Metric: 95%" in _GLOBAL_TEXT_LINES

    assert TEXT_STORE_KEY in st.session_state
    assert st.session_state[TEXT_STORE_KEY] == ["Metric: 95%"]


def test_get_export_data_reads_from_session_state():
    st.session_state[FIG_STORE_KEY] = {"figX": {"title": "A", "fig": go.Figure()}}
    st.session_state[TEXT_STORE_KEY] = ["LineA", "LineB"]

    figs, text = get_export_data()

    assert "figX" in figs
    assert text == ["LineA", "LineB"]


def test_get_export_data_falls_back_to_global_store():
    
    _GLOBAL_FIG_STORE["figG"] = {"title": "Global", "fig": go.Figure()}
    _GLOBAL_TEXT_LINES.append("GlobalText")

    figs, text = get_export_data()

    assert "figG" in figs
    assert "GlobalText" in text
