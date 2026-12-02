import os
import re
import html
import time
import uuid
import streamlit as st
import database as db
import ui_tabs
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

    saved_tests = db.get_saved_test_names()
    if not saved_tests:
        st.info("No tests published yet. Click the **🔒 Faculty / Admin Studio** tab on the right to build your first JEE test paper.")
        return

    c1, c2, c3 = st.columns(3)
    raw_name = c1.text_input("Your Display Name (No Signup Needed):", value="JEE Aspirant")
    selected_test = c2.selectbox("Select Free Test Paper:", saved_tests)
    raw_ref = c3.text_input("Referral Code (Optional):", placeholder="e.g., LAUNCH2027")

    display_name = clean_input_text(raw_name, 40) or "JEE Aspirant"
    ref_code = clean_input_text(raw_ref, 30)
    auto_student_id = f"{display_name.lower().replace(' ', '_')}_{st.session_state.guest_uid}"

    exam_level, questions = db.load_saved_test(selected_test)
    if not questions:
        st.warning("Please select a valid test paper or generate a new one in **🔒 Faculty / Admin Studio**.")
        return

    test_slug = "".join(c if c.isalnum() else "_" for c in str(selected_test))

    if st.session_state.get("active_test") != selected_test:
        st.session_state.active_test = selected_test
        st.session_state.submitted = False
        st.session_state.saved_to_db = False
        st.session_state.user_answers = {}
        st.session_state.marked_review = set()
        st.session_state.current_q = 0
        st.session_state.start_time = time.time()

    if not st.session_state.get("submitted", False):
        total_allowed_sec = len(questions) * 180
        elapsed_sec = int(time.time() - st.session_state.start_time)
        rem_sec = max(0, total_allowed_sec - elapsed_sec)

        if rem_sec == 0:
            st.warning("⏰ Time is up! Auto-submitting your exam...")
            st.session_state.submitted = True
            st.rerun()

        mins, secs = divmod(rem_sec, 60)

        t1, t2, t3 = st.columns(3)
        t1.subheader(f"🖥️ {selected_test} ({exam_level})")
        t2.metric("⏱️ Time Left", f"{mins:02d}:{secs:02d}")
        t3.metric("📊 Attempted", f"{len(st.session_state.user_answers)} / {len(questions)}")
        st.divider()

        exam_col, palette_col = st.columns(2)
        q_idx = st.session_state.current_q
        q = questions[q_idx]

        box = exam_col.container(border=True)
        box.caption(f"QUESTION {q_idx + 1} OF {len(questions)}  |  {q['subject']}  |  Source: {q['source_tag']}  |  Marking: +4 / -1")
        box.markdown(f"#### {q['question_text']}")

        prev_idx = st.session_state.user_answers.get(q_idx, None)
        choice = box.radio("Select your answer:", q["options"], index=prev_idx, key=f"radio_{test_slug}_{q_idx}")
        if choice is not None:
            st.session_state.user_answers[q_idx] = q["options"].index(choice)

        n1, n2, n3, n4 = exam_col.columns(4)
        if n1.button("⬅️ Prev", disabled=(q_idx == 0), use_container_width=True):
            st.session_state.current_q -= 1
            st.rerun()

        if n2.button("Clear", use_container_width=True):
            st.session_state.user_answers.pop(q_idx, None)
            st.session_state.marked_review.discard(q_idx)
            st.rerun()

        if n3.button("🟣 Review & Next", use_container_width=True):
            st.session_state.marked_review.add(q_idx)
            if q_idx < len(questions) - 1:
                st.session_state.current_q += 1
            st.rerun()

        if q_idx < len(questions) - 1:
            if n4.button("Save & Next ➡️", type="primary", use_container_width=True):
                st.session_state.marked_review.discard(q_idx)
                st.session_state.current_q += 1
                st.rerun()
        else:
            if n4.button("✅ Submit", type="primary", use_container_width=True):
                st.session_state.submitted = True
                st.rerun()

        p_box = palette_col.container(border=True)
        p_box.markdown("#### 🧭 NTA Question Palette")
        p_box.caption("🟢 Answered  |  🟣 Marked for Review  |  ⚪ Unanswered")
        p_cols = p_box.columns(4)
        for i in range(len(questions)):
            is_rev = i in st.session_state.marked_review
            is_ans = i in st.session_state.user_answers
            label = f"🟣 {i+1}" if is_rev else (f"🟢 {i+1}" if is_ans else f"⚪ {i+1}")
            if p_cols[i % 4].button(label, key=f"pal_{test_slug}_{i}", use_container_width=True):
                st.session_state.current_q = i
                st.rerun()

        p_box.divider()
        if p_box.button("🏁 Final Submit Entire Exam", type="primary", use_container_width=True):
            st.session_state.submitted = True
            st.rerun()
        return

    total_s = math_s = phys_s = chem_s = attempted = correct_cnt = 0
    for idx, q in enumerate(questions):
        u_ans = st.session_state.user_answers.get(idx, -1)
        c_ans = q["correct_option_index"]
        if u_ans != -1:
            attempted += 1
            pts = 4 if u_ans == c_ans else -1
