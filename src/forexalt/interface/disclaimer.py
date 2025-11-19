import streamlit as st

from .routing import qp_get, qp_update

DISCLAIMER_TEXT = """
This application is strictly for **educational** and **research** purposes.
It **does not** constitute financial advice. Do **not** use it to make investment decisions.
Past performance is not indicative of future results.
"""


def show_disclaimer_once() -> None:
    """
    Display the disclaimer only once (persisted via the ?ok=1 query parameter).

    Logic:
    - If the URL already has ?ok=1 → consider the disclaimer accepted.
    - If the session state already knows the choice → do nothing.
    - Otherwise, open a dialog asking the user to accept or decline.
    """
    if qp_get("ok", "") == "1":
        st.session_state["accepted_disclaimer"] = True
        return

    if st.session_state.get("accepted_disclaimer", None) is not None:
        return

    try:
        try:
            dialog = st.dialog("Disclaimer", width="large")
        except Exception:
            dialog = st.experimental_dialog("Disclaimer")

        @dialog
        def _dlg():
            st.markdown(DISCLAIMER_TEXT)
            c1, c2 = st.columns(2)

            with c1:
                if st.button("I Accept", type="primary", use_container_width=True):
                    st.session_state["accepted_disclaimer"] = True
                    qp_update(ok="1")
                    st.rerun()

            with c2:
                if st.button("I Decline", use_container_width=True):
                    st.session_state["accepted_disclaimer"] = False
                    st.rerun()

        _dlg()

    except Exception:
        st.warning(DISCLAIMER_TEXT)
        if st.button("I Accept", type="primary"):
            st.session_state["accepted_disclaimer"] = True
            qp_update(ok="1")
            st.rerun()
