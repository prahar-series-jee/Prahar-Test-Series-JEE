import streamlit as st

def inject_prahar_motion_theme():
    st.markdown(
        """
        <style>
        div[data-testid="stMetric"], div[data-testid="stForm"] {
            background: linear-gradient(145deg, #0f172a, #1e293b);
            border: 1px solid rgba(212, 175, 55, 0.45);
            border-radius: 12px;
            padding: 12px;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(90deg, #d4af37, #f59e0b);
            color: #0b132b;
            font-weight: 700;
            border: none;
            border-radius: 10px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
