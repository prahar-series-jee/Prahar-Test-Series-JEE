import os
import re
import json
import uuid
import random
from datetime import datetime, timezone, timedelta
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

try:
    import database as db
except ModuleNotFoundError:
    class db:
        @staticmethod
        def get_saved_test_names():
            return []
        @staticmethod
        def get_test_questions(name):
            return []

try:
    import ui_tabs
except ModuleNotFoundError:
    class ui_tabs:
        @staticmethod
        def render_planner_tab():
            st.info("Smart Revision Planner: upload ui_tabs.py to your GitHub root folder.")
        @staticmethod
        def render_rank_tab():
            st.info("All-India Rank Leaderboard: upload ui_tabs.py to your GitHub root folder.")
        @staticmethod
        def render_admin_tab(api_key, admin_secret):
            st.info("Faculty / Admin Studio: upload ui_tabs.py to your GitHub root folder.")

try:
    import theme
except ModuleNotFoundError:
    class theme:
        @staticmethod
        def inject_prahar_motion_theme():
            pass

try:
    import prahar_prediction
except ModuleNotFoundError:
    class prahar_prediction:
        @staticmethod
        def render_prahar_prediction_tab(api_key, selected_language):
            st.info("Prahar Prediction Series: upload prahar_prediction.py to your GitHub root folder.")

try:
    import lab_3d
except ModuleNotFoundError:
    class lab_3d:
        @staticmethod
        def render_3d_lab_tab(api_key, selected_language):
            st.info("3D Concept Lab: upload lab_3d.py to your GitHub root folder.")
        @staticmethod
        def render_wrong_answer_and_practice(*args, **kwargs):
            pass

try:
    import extra_features as ef
except ModuleNotFoundError:
    class ef:
        @staticmethod
        def render_formula_flashcards_tab(api_key, selected_language):
            st.info("Formula Flashcards & Trap Revision: upload extra_features.py to your GitHub root folder.")
        @staticmethod
        def render_doubt_portal_tab(api_key, guest_uid, selected_language):
            st.info("AI Doubt Portal: upload extra_features.py to your GitHub root folder.")

st.set_page_config(
    page_title="Prahar Test Series | Free JEE Main & Advanced CBT",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "guest_uid" not in st.session_state:
    st.session_state.guest_uid = str(uuid.uuid4())[:8]
if "human_verified" not in st.session_state:
    st.session_state.human_verified = False

api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
ADMIN_SECRET = st.secrets.get("ADMIN_PASSWORD", os.environ.get("ADMIN_PASSWORD", ""))

with st.sidebar:
    st.markdown("## 🎯 PRAHAR TEST SERIES")
    st.caption("By Mission JEET • 100% Free Forever • Zero Login")
    selected_language = st.selectbox(
        "🌐 Preferred Language:",
        ["English", "Hindi (हिन्दी)", "Bengali (বাংলা)", "Marathi (मराठी)", "Telugu (తెలుగు)", "Tamil (தமிழ்)", "Gujarati (ગુજરાતી)", "Kannada (ಕನ್ನಡ)"],
        index=0,
    )
    st.success(f"Guest Aspirant ID: `PRAHAR-{st.session_state.guest_uid.upper()}`")
    if not api_key:
        st.warning("Add `GEMINI_API_KEY` in Streamlit Secrets to activate AI question generation.")

BOT_CHALLENGES = [
    ("What is the derivative d/dx (x²)?", ["x", "2x", "x²", "2"], "2x"),
    ("What is the SI unit of Magnetic Flux?", ["Tesla", "Weber", "Henry", "Gauss"], "Weber"),
    ("What is the hybridization of carbon in Methane (CH₄)?", ["sp", "sp²", "sp³", "dsp²"], "sp³"),
    ("What is the value of ∫₀¹ 2x dx ?", ["0", "1", "2", "4"], "1"),
    ("Dimensional formula of Planck's constant (h) matches which quantity?", ["Linear Momentum", "Angular Momentum", "Torque", "Power"], "Angular Momentum"),
    ("Which acid is known as Oil of Vitriol?", ["HNO₃", "HCl", "H₂SO₄", "H₃PO₄"], "H₂SO₄"),
    ("What is sin(90° − θ) equal to?", ["sin θ", "cos θ", "tan θ", "−cos θ"], "cos θ"),
    ("Escape velocity from Earth's surface is approximately:", ["7.9 km/s", "9.8 km/s", "11.2 km/s", "15.0 km/s"], "11.2 km/s"),
]

PREPREPARED_TESTS = {
    "📘 Prahar JEE Main 2027 Full-Syllabus Mock #1 (Instant Load)": [
        {
            "question_text": "[Physics • Electrostatics] Two point charges +4q and −q are placed at x = 0 and x = d. At what position on the x-axis is the net electric field zero?",
            "options": ["x = d/2", "x = 2d", "x = −d", "x = d/3"],
            "correct_option_index": 1,
            "step_by_step_solution": "Net field E = 0 lies outside the charges closer to the smaller magnitude charge (−q). Setting k(4q)/x² = k(q)/(x−d)² gives 2/x = 1/(x−d) ⇒ x = 2d."
        },
        {
            "question_text": "[Chemistry • Chemical Bonding] Which of the following species has a linear shape according to VSEPR theory?",
            "options": ["SO₂", "I₃⁻", "H₂O", "ClF₃"],
            "correct_option_index": 1,
            "step_by_step_solution": "I₃⁻ has 2 bond pairs and 3 equatorial lone pairs (sp³d hybridization), giving a perfectly linear geometry with 180° bond angle."
        },
        {
            "question_text": "[Mathematics • Definite Integration] Evaluate the definite integral I = ∫₀^(π/2) [sin³x / (sin³x + cos³x)] dx.",
            "options": ["π/2", "π/4", "π/6", "1/2"],
            "correct_option_index": 1,
            "step_by_step_solution": "Using King's Property ∫₀ᵃ f(x)dx = ∫₀ᵃ f(a−x)dx, 2I = ∫₀^(π/2) 1 dx = π/2 ⇒ I = π/4."
        },
        {
            "question_text": "[Physics • Modern Physics] If the kinetic energy of a free electron is doubled, its de Broglie wavelength changes by a factor of:",
            "options": ["2", "1/2", "1/√2", "√2"],
            "correct_option_index": 2,
            "step_by_step_solution": "de Broglie wavelength λ = h / √(2mK). When K becomes 2K, λ' = λ / √2."
        },
        {
            "question_text": "[Chemistry • Thermodynamics] For an isothermal reversible expansion of an ideal gas, which statement is ALWAYS true?",
            "options": ["ΔU > 0", "ΔH = 0", "q = 0", "w = 0"],
            "correct_option_index": 1,
            "step_by_step_solution": "For an ideal gas, internal energy U and enthalpy H depend only on temperature. Since ΔT = 0 in an isothermal process, ΔU = 0 and ΔH = 0."
        },
    ],
    "🔥 Prahar JEE Advanced 2027 Ranker Mock #1 (Instant Load)": [
        {
            "question_text": "[Physics • Rotational Mechanics] A uniform solid cylinder of mass M and radius R rolls without slipping down an incline of angle θ. What is its linear acceleration?",
            "options": ["(2/3)g sinθ", "(5/7)g sinθ", "(1/2)g sinθ", "g sinθ"],
            "correct_option_index": 0,
            "step_by_step_solution": "a = g sinθ / (1 + I/MR²). For a solid cylinder, I = (1/2)MR², so a = g sinθ / (1 + 1/2) = (2/3)g sinθ."
        },
        {
            "question_text": "[Chemistry • Organic Mechanisms] Which carbocation exhibits the highest thermodynamic stability?",
            "options": ["(CH₃)₃C⁺", "C₆H₅CH₂⁺", "(C₆H₅)₃C⁺", "CH₂=CH−CH₂⁺"],
            "correct_option_index": 2,
            "step_by_step_solution": "Triphenylmethyl carbocation (C₆H₅)₃C⁺ is stabilized by extensive resonance delocalization across three benzene rings."
        },
        {
            "question_text": "[Mathematics • Limits] Find lim(x→0) [ (1 − cos 2x) / x² ].",
            "options": ["0", "1", "2", "4"],
            "correct_option_index": 2,
            "step_by_step_solution": "1 − cos 2x = 2 sin²x. Thus lim(x→0) [2 (sin x / x)²] = 2(1)² = 2."
        },
        {
            "question_text": "[Physics • Current Electricity] A wire of resistance 16 Ω is melted and drawn into a wire of half its original radius. What is its new resistance?",
            "options": ["64 Ω", "128 Ω", "256 Ω", "32 Ω"],
            "correct_option_index": 2,
            "step_by_step_solution": "Volume stays constant: R ∝ 1/r⁴. Halving radius (r' = r/2) multiplies resistance by 2⁴ = 16 ⇒ 16 × 16 = 256 Ω."
        },
        {
            "question_text": "[Mathematics • Complex Numbers] If |z − 4| = |z − 2|, the locus of z in the Argand plane is:",
            "options": ["Circle of radius 2", "Straight line Re(z) = 3", "Straight line Im(z) = 3", "Parabola"],
            "correct_option_index": 1,
            "step_by_step_solution": "|z − 4| = |z − 2| represents the perpendicular bisector of (2, 0) and (4, 0), which is the vertical line x = Re(z) = 3."
        },
    ],
}

def render_floating_jee_countdown():
    target_iso = "2027-01-22T09:00:00+05:30"
    exam_badge = "JEE MAIN 2027 SESSION 1"
    quote_today = "Every tough mock question you solve today saves 4 marks on exam day."
    components.html(
        f"""
        <div style="background: linear-gradient(135deg, #0B132B, #1E293B); border: 2px solid #D4AF37; border-radius: 12px; padding: 12px 16px; color: #F8FAFC; font-family: system-ui, sans-serif;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <span style="color:#FACC15; font-weight:700; font-size:13px;">🎯 NEXT EXAM: {exam_badge}</span>
                <span id="jee-timer" style="font-size:18px; font-weight:800; color:#4ADE80; letter-spacing:0.5px;">Loading timer...</span>
            </div>
            <div style="margin-top:6px; font-size:12.5px; color:#E2E8F0; font-style:italic;">💡 Daily Motivation: "{quote_today}"</div>
        </div>
        <script>
        const targetTime = new Date("{target_iso}").getTime();
        function updateClock() {{
            const now = new Date().getTime();
            const diff = Math.max(0, targetTime - now);
            const days = Math.floor(diff / (1000 * 60 * 60 * 24));
            const hours = Math.floor((diff / (1000 * 60 * 60)) % 24);
