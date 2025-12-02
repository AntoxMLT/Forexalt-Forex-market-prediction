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
        fake_streamlit.query_params.get = {"page": "rates"}.get

        assert qp_get("page", "home") == "rates"
        assert qp_get("missing_key", "default_val") == "default_val"

    def test_qp_get_fallback(self, fake_streamlit):
        """
        If st.query_params.get() raises an Exception, qp_get() must fall back to
        st.experimental_get_query_params() and extract the correct value.
        """
        flags = {"primary_called": False}

        def raise_exception(*args, **kwargs):
            flags["primary_called"] = True
            raise Exception("New API failed")

        fake_streamlit.query_params.get = raise_exception
        fake_streamlit.experimental_get_query_params = lambda: {"page": ["pred"]}

        assert qp_get("page", "home") == "pred"
        assert flags["primary_called"] is True

    def test_qp_update_normal(self, fake_streamlit):
        """
        qp_update() should call st.query_params.update() normally
        when no exception is raised.
        """
        calls = {"standard": None, "fallback": None}
        fake_streamlit.query_params.update = lambda d: calls.update({"standard": d})
        fake_streamlit.experimental_set_query_params = lambda **kw: calls.update({"fallback": kw})

        qp_update(page="rates")

        assert calls["standard"] == {"page": "rates"}
        assert calls["fallback"] is None

    def test_qp_update_fallback(self, fake_streamlit):
        """
        If st.query_params.update() raises an Exception, qp_update() must fall back to
        st.experimental_set_query_params().
        """
        calls = {"primary_attempted": False, "fallback_data": None}

        def raise_exception(*args, **kwargs):
            calls["primary_attempted"] = True
            raise Exception("New API failed")

        fake_streamlit.query_params.update = raise_exception
        fake_streamlit.experimental_set_query_params = lambda **kw: calls.update(
            {"fallback_data": kw}
        )

        qp_update(page="pred")

        assert calls["primary_attempted"] is True
        assert calls["fallback_data"] == {"page": "pred"}
