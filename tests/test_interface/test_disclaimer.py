import sys
import pytest
from types import SimpleNamespace

# ---------------------------------------------------------------------------
# Fake Streamlit 
# ---------------------------------------------------------------------------
fake_st = SimpleNamespace(
    session_state={},
    dialog=lambda *a, **k: None,
    warning=lambda *a, **k: None,
    button=lambda *a, **k: False, 
)
sys.modules["streamlit"] = fake_st

from forexalt.interface.disclaimer import show_disclaimer_once


@pytest.fixture(autouse=True)
def reset_fake_streamlit():
    """Reset Streamlit session + mocks before each test."""
    fake_st.session_state = {}
    fake_st.dialog = lambda *a, **k: None 
    yield


class TestDisclaimer:
    """
    Unit tests for the show_disclaimer_once() logic.

    Covered:
        - Auto-acceptance when ?ok=1 is present
        - Dialog appears when nothing is accepted yet
        - No dialog if already accepted
    """

    def test_auto_accept_from_query_param(self, monkeypatch):
        """If qp_get returns '1', the disclaimer must be auto-accepted."""
        monkeypatch.setattr(
            "forexalt.interface.disclaimer.qp_get",
            lambda name, default=None: "1",
        )

        show_disclaimer_once()

        assert fake_st.session_state.get("accepted_disclaimer") is True

    def test_dialog_opens_when_not_accepted_yet(self, monkeypatch):
        """
        If qp_get returns empty and no prior acceptance exists,
        a dialog must be created → app is blocking.
        """
        calls = {"count": 0}

        def fake_dialog(*args, **kwargs):
            calls["count"] += 1

        monkeypatch.setattr("forexalt.interface.disclaimer.qp_get", lambda *a, **k: "")
        monkeypatch.setattr("streamlit.dialog", fake_dialog)

        show_disclaimer_once()

        assert calls["count"] == 1  

    def test_no_dialog_if_already_accepted(self, monkeypatch):
        """If accepted_disclaimer is already True, no dialog should appear."""
        fake_st.session_state["accepted_disclaimer"] = True

        calls = {"count": 0}

        def fake_dialog(*a, **k):
            calls["count"] += 1

        monkeypatch.setattr("forexalt.interface.disclaimer.qp_get", lambda *a, **k: "")
        monkeypatch.setattr("streamlit.dialog", fake_dialog)

        show_disclaimer_once()

        assert calls["count"] == 0 
