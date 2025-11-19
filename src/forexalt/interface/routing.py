import streamlit as st


def qp_get(name: str, default: str) -> str:
    """
    Read a query parameter from the URL, with backward compatibility.

    Uses `st.query_params` when available, falls back to
    `st.experimental_get_query_params()` on older Streamlit versions.
    """
    try:
        return st.query_params.get(name, default)
    except Exception:
        return st.experimental_get_query_params().get(name, [default])[0]


def qp_update(**kwargs) -> None:
    """
    Update query parameters in the URL.

    Uses `st.query_params.update()` when available, falls back to
    `st.experimental_set_query_params()` on older Streamlit versions.
    """
    try:
        st.query_params.update(kwargs)
    except Exception:
        st.experimental_set_query_params(**kwargs)
