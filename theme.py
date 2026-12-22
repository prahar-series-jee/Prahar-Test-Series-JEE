import streamlit as st

def inject_prahar_motion_theme():
    st.markdown(
        """
        <style>
        @keyframes fadeSlideUp {
            from { opacity: 0; transform: translateY(14px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes goldPulse {
            0%, 100% { box-shadow: 0 0 8px rgba(212, 175, 55, 0.25); }
            50% { box-shadow: 0 0 20px rgba(212, 175, 55, 0.65); }
        }
        .main .block-container {
            animation: fadeSlideUp 0.55s ease-out;
        }
        div[data-testid="stMetric"], div[data-testid="stForm"], div.stAlert {
            background: linear-gradient(145deg, #0f172a, #1e293b);
            border: 1px solid rgba(212, 175, 55, 0.45);
            border-radius: 14px;
            padding: 14px;
            animation: fadeSlideUp 0.6s ease-out;
            transition: transform 0.25s ease, box-shadow 0.25s ease;
        }
        div[data-testid="stMetric"]:hover {
            transform: translateY(-3px);
            animation: goldPulse 2s infinite;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(90deg, #d4af37, #f59e0b);
            color: #0b132b;
            font-weight: 700;
            border: none;
            border-radius: 10px;
            transition: transform 0.2s ease, filter 0.2s ease;
        }
        .stButton > button[kind="primary"]:hover {
            transform: scale(1.02);
            filter: brightness(1.08);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
