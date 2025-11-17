import pytest
from forexalt.interface.routing import qp_get, qp_update


class TestRouting:
    """
    Unit tests for qp_get() and qp_update().

    These tests verify:
        - Normal behavior when Streamlit's query_params functions work.
        - Fallback behavior when query_params.get() or update() raises an exception.
        - Correct usage of experimental_get_query_params() and experimental_set_query_params().
        - Proper routing logic with the fake Streamlit module provided by conftest.py.
    """

    def test_qp_get_normal(self, fake_streamlit):
        """
        qp_get() should return the value provided by st.query_params.get()
        when no exception is raised.
        """
        fake_streamlit.query_params.get = lambda k, d=None: "rates"

        assert qp_get("page", "home") == "rates"

    def test_qp_get_fallback(self, fake_streamlit):
        """
        If st.query_params.get() raises an Exception, qp_get() must fall back to
        st.experimental_get_query_params() and extract the correct value.
        """
        fake_streamlit.query_params.get = lambda *_a, **_k: (_ for _ in ()).throw(Exception())
        fake_streamlit.experimental_get_query_params = lambda: {"page": ["pred"]}

        assert qp_get("page", "home") == "pred"

    def test_qp_update_normal(self, fake_streamlit):
        """
        qp_update() should call st.query_params.update() normally
        when no exception is raised.
        """
        calls = {}
        fake_streamlit.query_params.update = lambda d: calls.update({"value": d})

        qp_update(page="rates")

        assert calls["value"] == {"page": "rates"}

    def test_qp_update_fallback(self, fake_streamlit):
        """
        If st.query_params.update() raises an Exception, qp_update() must fall back to
        st.experimental_set_query_params().
        """
        fake_streamlit.query_params.update = lambda *_a, **_k: (_ for _ in ()).throw(Exception())
        calls = {}
        fake_streamlit.experimental_set_query_params = lambda **kw: calls.update(kw)

        qp_update(page="pred")

        assert calls == {"page": "pred"}
