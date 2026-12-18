import os
import json
import uuid
import hmac
from datetime import datetime, timezone, timedelta
import streamlit as st
import streamlit.components.v1 as components
import database as db
import ui_tabs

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
            st.info("Prahar Prediction Series: upload prahar_prediction.py to your GitHub root folder to activate.")

try:
    import lab_3d
except ModuleNotFoundError:
    class lab_3d:
        @staticmethod
        def render_3d_lab_tab(api_key, selected_language):
            st.info("3D Concept Lab: upload lab_3d.py to your GitHub root folder to activate.")
        @staticmethod
        def render_wrong_answer_and_practice(*args, **kwargs):
            pass

try:
    import extra_features as ef
except ModuleNotFoundError:
    class ef:
        @staticmethod
        def render_formula_flashcards_tab(api_key, selected_language):
            st.info("Formula Flashcards & Trap Revision: upload extra_features.py to your GitHub root folder to activate.")
        @staticmethod
        def render_doubt_portal_tab(api_key, guest_uid, selected_language):
            st.info("AI Doubt Portal: upload extra_features.py to your GitHub root folder to activate.")



from manim_engine import VOICE_MAP

db.init_db()
os.makedirs("knowledge_base", exist_ok=True)

st.set_page_config(
    page_title="PRAHAR TEST SERIES | All-India JEE CBT & Mission JEET AI Engine",
    layout="wide"
)

if "guest_uid" not in st.session_state:
    st.session_state.guest_uid = f"aspirant_{uuid.uuid4().hex[:8]}"

if "human_verified" not in st.session_state:
    st.session_state.human_verified = False


def clean_input_text(raw: str, max_len: int = 60) -> str:
    if not raw:
        return ""
    stripped = re.sub(r"<[^>]*?>", "", str(raw)).strip()
    return html.escape(stripped)[:max_len]


DAILY_QUOTES = (
    "Every numerical you solve today brings IIT one step closer. Keep pushing!",
    "Consistency beats intensity—2 hours of deep PCM practice daily builds AIR < 500.",
    "Don't fear tough Irodov or Black Book problems; every mistake today saves +4 marks on exam day.",
    "Your rank is decided in the quiet hours when nobody is watching. Stay locked in!",
    "Concept clarity first, speed second, accuracy always. You are built for IIT!",
    "One more revision cycle, one more mock analysis—turn your weak chapter into your weapon.",
    "Greatness in JEE isn't luck; it's disciplined daily Prahar on Physics, Chemistry & Math."
)


def get_daily_motivation() -> str:
    day_index = datetime.now().timetuple().tm_yday % len(DAILY_QUOTES)
    return DAILY_QUOTES[day_index]


# Floating Bottom-Right "Ask Doubt" Popover CSS + Theme Styling
st.markdown("""
    <style>
    div[data-testid="stPopover"] {
        position: fixed !important;
        bottom: 24px !important;
        right: 26px !important;
        z-index: 99999 !important;
    }
    div[data-testid="stPopover"] > button {
        background: linear-gradient(135deg, #1E3A8A, #0F172A) !important;
        color: #FACC15 !important;
        border: 2px solid #D4AF37 !important;
        border-radius: 999px !important;
        padding: 10px 22px !important;
        font-weight: 700 !important;
        font-size: 15px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35) !important;
    }
    </style>
""", unsafe_allow_html=True)

if os.path.exists("prahar_logo.png"):
    st.sidebar.image("prahar_logo.png", width=160)
st.sidebar.markdown("### ⚔️ PRAHAR TEST SERIES")
st.sidebar.caption("100% Free • Zero Signup • 24/7 Protected")
st.sidebar.divider()

st.sidebar.markdown("#### 🎨 Portal Theme")
theme_choice = st.sidebar.selectbox(
    "Choose Display Theme:",
    ["System (Default)", "Light Mode", "Dark Mode"],
    index=0
)

if theme_choice == "Light Mode":
    st.markdown("""
        <style>
        :root {
            --primary-color: #1E3A8A;
            --background-color: #FFFFFF;
            --secondary-background-color: #F1F5F9;
            --text-color: #0F172A;
        }
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div {
            background-color: #F1F5F9 !important;
            color: #0F172A !important;
        }
        .stTextInput input, .stSelectbox div[data-baseweb="select"] > div, .stTextArea textarea, [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #F8FAFC !important;
            color: #0F172A !important;
            border-color: #CBD5E1 !important;
        }
        h1, h2, h3, h4, p, label, span, div {
            color: #0F172A;
        }
        .stButton button[kind="primary"] {
            background-color: #1E3A8A !important;
            color: #FFFFFF !important;
        }
        .stButton button[kind="primary"] p, .stButton button[kind="primary"] span {
            color: #FFFFFF !important;
        }
        </style>
    """, unsafe_allow_html=True)
elif theme_choice == "Dark Mode":
    st.markdown("""
        <style>
        :root {
            --primary-color: #D4AF37;
            --background-color: #0B132B;
            --secondary-background-color: #1C2541;
            --text-color: #F8FAFC;
        }
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {
            background-color: #0B132B !important;
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div {
            background-color: #111827 !important;
            color: #F8FAFC !important;
        }
        .stTextInput input, .stSelectbox div[data-baseweb="select"] > div, .stTextArea textarea, [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #1C2541 !important;
            color: #F8FAFC !important;
            border-color: #334155 !important;
        }
        h1, h2, h3, h4, p, label, span {
            color: #F8FAFC !important;
        }
        </style>
    """, unsafe_allow_html=True)

st.sidebar.markdown("#### 🌐 Language & Deaf Access (ISL)")
selected_language = st.sidebar.selectbox(
    "Explanation Language / ISL:",
    list(VOICE_MAP.keys()),
    index=0
)
st.sidebar.divider()

api_key = ""
try:
    api_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    api_key = os.environ.get("GEMINI_API_KEY", "")

if not api_key:
    api_key = st.sidebar.text_input("🔑 Enter Gemini API Key:", type="password")

if api_key:
    st.sidebar.success("✅ API Key Loaded")

try:
    ADMIN_SECRET = st.secrets.get("ADMIN_PASSWORD", "prahar2026")
except Exception:
    ADMIN_SECRET = os.environ.get("ADMIN_PASSWORD", "prahar2026")


def render_floating_jee_countdown():
    """Floating Class-Aware Live JEE Countdown Window + Daily Motivational Quote."""
    with st.expander("⏳ Live Next JEE Exam Countdown & Daily Motivation (Select Your Class)", expanded=True):
        c_cls, c_clock = st.columns([1, 2])
        student_class = c_cls.selectbox(
            "Which class are you studying in right now?",
            [
                "Class 12 / Dropper (Target: JEE 2027)",
                "Class 11 (Target: JEE 2028)",
                "Class 10 Foundation (Target: JEE 2029)"
            ],
            key="student_class_selector"
        )
        if "2027" in student_class:
            target_iso = "2027-01-22T09:00:00+05:30"
            exam_badge = "JEE Main 2027 Session 1"
        elif "2028" in student_class:
            target_iso = "2028-01-22T09:00:00+05:30"
            exam_badge = "JEE Main 2028 Session 1"
        else:
            target_iso = "2029-01-22T09:00:00+05:30"
            exam_badge = "JEE Main 2029 Session 1"

        quote_today = get_daily_motivation()
        with c_clock:
            components.html(f"""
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
                    const mins = Math.floor((diff / (1000 * 60)) % 60);
                    const secs = Math.floor((diff / 1000) % 60);
                    document.getElementById("jee-timer").innerText = days + "d : " + String(hours).padStart(2,'0') + "h : " + String(mins).padStart(2,'0') + "m : " + String(secs).padStart(2,'0') + "s";
                }}
                updateClock();
                setInterval(updateClock, 1000);
                </script>
            """, height=96)


def render_bot_shield_check() -> bool:
    if st.session_state.human_verified:
        return True
    st.info("🛡️ **Quick 1-Second JEE Anti-Bot Verification** (Protects portal 24/7 without requiring login)")
    c_cap1, c_cap2 = st.columns([2, 1])
    ans = c_cap1.radio(
        "Verify you are a JEE Aspirant: What is the derivative d/dx (x²) ?",
        ["x", "2x", "x²", "2"],
        horizontal=True,
        index=None,
        key="jee_bot_captcha"
    )
    if c_cap2.button("✅ Verify & Enter", type="primary"):
        if ans == "2x":
            st.session_state.human_verified = True
            st.rerun()
        else:
            st.error("Select the correct derivative (2x) to verify.")
    return False
def render_test_tab():
    if not render_bot_shield_check():
        return

    saved_tests = db.get_saved_test_names() if hasattr(db, "get_saved_test_names") else []
    test_choices = saved_tests + ["⚡ Instant AI JEE Main PCM Mock (Live)", "🔥 Instant AI JEE Advanced Mock (Live)"]

    c1, c2, c3 = st.columns(3)
    raw_name = c1.text_input("Your Display Name (No Signup Needed):", value="JEE Aspirant")
    selected_test = c2.selectbox("Select Free Test Paper:", test_choices)
    q_num_choice = c3.selectbox("Questions Count:", [5, 10, 25], index=0)

    if st.button("🚀 Start Free JEE Mock Test", type="primary"):
        st.session_state["active_test_name"] = selected_test
        st.session_state["active_student_name"] = raw_name.strip() or "JEE Aspirant"
        qs = []
        if hasattr(db, "get_test_questions") and selected_test in saved_tests:
            qs = db.get_test_questions(selected_test) or []
        if not qs and api_key:
            from google import genai
            with st.spinner(f"Preparing {q_num_choice} NTA-Style JEE Questions in {selected_language}..."):
                client = genai.Client(api_key=api_key)
                prompt = (
                    f"Create {q_num_choice} original NTA-style JEE questions for '{selected_test}' in {selected_language}. "
                    f"Return ONLY valid JSON list of objects with keys: "
                    f"question_text, options (4 strings), correct_option_index (0-3), step_by_step_solution."
                )
                try:
                    raw = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt).text.strip()

                    qs = json.loads(raw.replace("```json", "").replace("```", "").strip())
                except Exception as err:
                    st.error(f"Could not load questions: {err}")
        st.session_state["active_test_qs"] = qs

    questions = st.session_state.get("active_test_qs", [])
    if questions:
        st.markdown(f"### 📝 {st.session_state.get('active_test_name')} — {len(questions)} Questions")
        user_answers = {}
        for idx, q in enumerate(questions):
            st.markdown(f"**Q{idx+1}.** {q.get('question_text', '')}")
            choice = st.radio("Select Option:", q.get("options", []), index=None, key=f"cbt_q_{idx}")
            if choice is not None:
                user_answers[idx] = q.get("options", []).index(choice)

        if st.button("✅ Submit Mock Test & View Solutions", type="primary", key="btn_submit_cbt"):
            score = sum(4 if user_answers.get(i) == q.get("correct_option_index") else (-1 if i in user_answers else 0) for i, q in enumerate(questions))
            st.success(f"🎉 Submitted! Your Score: **{score} / {len(questions)*4}**")
            for idx, q in enumerate(questions):
                st.markdown(f"**Q{idx+1} Solution:** {q.get('step_by_step_solution', '')}")
                if idx in user_answers and user_answers[idx] != q.get("correct_option_index"):
                    lab_3d.render_wrong_answer_and_practice(q, user_answers[idx], api_key, selected_language, key_prefix=f"cbt_{idx}")

theme.inject_prahar_motion_theme()
render_floating_jee_countdown()

tab_test, tab_pred, tab_3d, tab_formulas, tab_doubt, tab_planner, tab_rank, tab_admin = st.tabs([
    "📝 Live NTA-Style JEE Test",
    "🎯 Prahar Prediction Series",
    "🧊 3D Concept Lab",
    "⚡ Quick Formula & Trap Revision",
    "🤖 Doubt Portal (10/Day + Vault)",
    "📅 2027 Test Calendar",
    "🏆 All-India Rank Leaderboard",
    "🔒 Faculty / Admin Studio"
])

with tab_test:
    render_test_tab()

with tab_pred:
    prahar_prediction.render_prahar_prediction_tab(api_key, selected_language)

with tab_3d:
    lab_3d.render_3d_lab_tab(api_key, selected_language)

with tab_formulas:
    ef.render_formula_flashcards_tab(api_key, selected_language)

with tab_doubt:
    if render_bot_shield_check():
        ef.render_doubt_portal_tab(api_key, st.session_state.guest_uid, selected_language)

with tab_planner:
    ui_tabs.render_planner_tab()

with tab_rank:
    ui_tabs.render_rank_tab()

with tab_admin:
    ui_tabs.render_admin_tab(api_key, ADMIN_SECRET)


