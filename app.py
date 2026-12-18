import os
import re
import json
import uuid
import hmac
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
            const mins = Math.floor((diff / (1000 * 60)) % 60);
            const secs = Math.floor((diff / 1000) % 60);
            document.getElementById("jee-timer").innerText = days + "d : " + String(hours).padStart(2,'0') + "h : " + String(mins).padStart(2,'0') + "m : " + String(secs).padStart(2,'0') + "s";
        }}
        updateClock();
        setInterval(updateClock, 1000);
        </script>
        """,
        height=96,
    )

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
        key="jee_bot_captcha",
    )
    if c_cap2.button("✅ Verify & Enter", type="primary"):
        if ans == "2x":
            st.session_state.human_verified = True
            st.rerun()
        else:
            st.error("Select the correct derivative (2x) to verify.")
    return False

def parse_safe_json(raw_text: str):
    cleaned = raw_text.strip().replace("```json", "").replace("```", "").strip()
    cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
    return json.loads(cleaned)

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
            with st.spinner(f"Preparing {q_num_choice} NTA-Style JEE Questions in {selected_language}..."):
                client = genai.Client(api_key=api_key)
                prompt = (
                    f"Create {q_num_choice} original NTA-style JEE questions for '{selected_test}' in {selected_language}. "
                    f"Return ONLY a valid JSON array of objects with keys: "
                    f"question_text, options (array of 4 strings), correct_option_index (0-3), step_by_step_solution."
                )
                try:
                    resp = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json"),
                    )
                    qs = parse_safe_json(resp.text)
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
    "🔒 Faculty / Admin Studio",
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
