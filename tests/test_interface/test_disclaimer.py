import pytest

from forexalt.interface.disclaimer import show_disclaimer_once


@pytest.fixture(autouse=True)
def reset_state(fake_streamlit, monkeypatch):
    """
    Inject fake Streamlit into disclaimer.py before every test.
    This guarantees the function uses our fake, not real streamlit.
    """
    monkeypatch.setattr("forexalt.interface.disclaimer.st", fake_streamlit)
    fake_streamlit.session_state = {}
    fake_streamlit.dialog = lambda *a, **k: None
    yield


class TestDisclaimer:
    """
    Unit tests for show_disclaimer_once().
    """

    def test_auto_accept_from_query_param(self, monkeypatch, fake_streamlit):
        """qp_get='1' → disclaimer must be auto-accepted."""
        calls = {"count": 0}
        monkeypatch.setattr(
            "forexalt.interface.disclaimer.qp_get",
            lambda *a, **k: "1",
        )
        monkeypatch.setattr(
            "forexalt.interface.disclaimer.st.dialog",
            lambda *a, **k: calls.update({"count": calls["count"] + 1}),
        )

        show_disclaimer_once()
        assert fake_streamlit.session_state.get("accepted_disclaimer") is True
        assert calls["count"] == 0

    def test_dialog_opens_when_not_accepted_yet(self, monkeypatch, fake_streamlit):
        """Dialog must open exactly once when nothing accepted yet."""
        calls = {"count": 0}

        def fake_dialog(*args, **kwargs):
            calls["count"] += 1

        monkeypatch.setattr("forexalt.interface.disclaimer.qp_get", lambda *a, **k: "")
        monkeypatch.setattr("forexalt.interface.disclaimer.st.dialog", fake_dialog)
        show_disclaimer_once()
        assert calls["count"] == 1
        assert fake_streamlit.session_state.get("accepted_disclaimer") is None

    def test_no_dialog_if_already_accepted(self, monkeypatch, fake_streamlit):
        """If already accepted, dialog must NOT appear."""
        fake_streamlit.session_state["accepted_disclaimer"] = True
        calls = {"count": 0}

        def fake_dialog(*args, **kwargs):
            calls["count"] += 1

        monkeypatch.setattr("forexalt.interface.disclaimer.qp_get", lambda *a, **k: "")
        monkeypatch.setattr("forexalt.interface.disclaimer.st.dialog", fake_dialog)
        show_disclaimer_once()
        assert calls["count"] == 0
        assert fake_streamlit.session_state.get("accepted_disclaimer") is True
