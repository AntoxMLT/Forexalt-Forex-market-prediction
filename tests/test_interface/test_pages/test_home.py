import sys
import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock 

# ---------------------------------------------------------------------------
# Fake Streamlit 
# ---------------------------------------------------------------------------
fake_st = SimpleNamespace(
    query_params=MagicMock(),
    experimental_get_query_params=MagicMock(return_value={}),
    experimental_set_query_params=MagicMock(),
    cache_data=lambda *a, **k: (lambda f: f),
    cache_resource=lambda *a, **k: (lambda f: f),
    session_state={},
    markdown=lambda *a, **k: None,
    error=lambda *a, **k: None,
    warning=lambda *a, **k: None,
    success=lambda *a, **k: None,
)

sys.modules["streamlit"] = fake_st

from forexalt.interface.pages.home import (
    _fmt_date,
    _logo_html,
    run_update_database,
)

@pytest.fixture(autouse=True)
def reset_session_state(monkeypatch):
    """Reset fake Streamlit state before each test."""
    fake_st.session_state = {}
    yield

class TestHomeUtils:
    """
    Unit tests for helper functions in home.py (pytest-only version).
    """

    def test_fmt_date_valid(self):
        """_fmt_date should properly format a valid timestamp."""
        import pandas as pd
        assert _fmt_date(pd.Timestamp("2024-03-11")) == "2024-03-11"

    def test_fmt_date_none(self):
        """_fmt_date(None) should return '—'."""
        assert _fmt_date(None) == "—"

    def test_fmt_date_invalid_object(self):
        """_fmt_date should fall back to string if incompatible object."""
        class X: pass
        assert isinstance(_fmt_date(X()), str)

    def test_logo_html_file_exists(self, monkeypatch):
        """If the logo exists, _logo_html should return an <img> tag."""

        class FakePath:
            def exists(self):
                return True

            def read_bytes(self):
                return b"fakeimage"

        monkeypatch.setattr(
            "forexalt.interface.pages.home.LOGO_PATH",
            FakePath(),
        )

        out = _logo_html()

        assert out.startswith("<img")
        assert "data:image/png;base64" in out

    def test_logo_html_file_missing(self, monkeypatch):
        """If no logo file exists, fallback should be the home icon."""
        
        class FakePath:
            def exists(self):
                return False

        monkeypatch.setattr(
            "forexalt.interface.pages.home.LOGO_PATH",
            FakePath(),
        )

        assert _logo_html() == "🏠"

