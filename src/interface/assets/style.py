import streamlit as st

def apply_forexalt_style():
    """Applique le style ForeXalt à toute la session."""
    st.markdown("""
    <style>
    [data-testid="stSidebar"] {
      background: #2A8C55 !important;
    }
    [data-testid="stSidebar"] * {
      color: #FFFFFF !important;
    }
    html, body, .stApp {
      background: #FFFFFF !important;
    }
    </style>
    """, unsafe_allow_html=True)
