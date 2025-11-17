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
)

sys.modules["streamlit"] = fake_st

from forexalt.interface.routing import qp_get, qp_update


@pytest.fixture(autouse=True)
def reset_fake_streamlit():
    """Reset fake Streamlit mocks before each test."""
    fake_st.query_params = MagicMock()
    fake_st.experimental_get_query_params.reset_mock()
    fake_st.experimental_set_query_params.reset_mock()
    yield

class TestRouting:
    """
    Unit tests for qp_get() and qp_update() written in pure pytest.

    Covered cases:
        - Normal query parameter read.
        - Fallback when st.query_params.get() fails.
        - Normal update of query parameters.
        - Fallback when st.query_params.update() fails.
    """

    def test_qp_get_normal(self):
        """qp_get should read correctly from st.query_params.get()."""
        fake_st.query_params.get.return_value = "rates"

        out = qp_get("page", "home")

        assert out == "rates"
        fake_st.query_params.get.assert_called_with("page", "home")

    def test_qp_get_fallback(self):
        """
        If st.query_params.get() raises an Exception, qp_get should fall back to
        st.experimental_get_query_params().
        """
        fake_st.query_params.get.side_effect = Exception()
        fake_st.experimental_get_query_params.return_value = {"page": ["pred"]}

        out = qp_get("page", "home")

        assert out == "pred"

    def test_qp_update_normal(self):
        """qp_update should call query_params.update() under normal conditions."""
        qp_update(page="rates")

        fake_st.query_params.update.assert_called_once_with({"page": "rates"})

    def test_qp_update_fallback(self):
        """
        If query_params.update() raises an Exception, qp_update should fall back to
        st.experimental_set_query_params().
        """
        fake_st.query_params.update.side_effect = Exception()

        qp_update(page="pred")

        fake_st.experimental_set_query_params.assert_called_once_with(page="pred")
