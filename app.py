import os
import re
import time
import uuid
import streamlit as st
from database import init_db, get_saved_test_names, load_saved_test, save_student_result
from ui_tabs import (
    render_handwritten_sheet, render_video_section,
    render_doubt_portal_tab, render_planner_tab, render_rank_tab, render_admin_tab
)
from manim_engine import VOICE_MAP

init_db()
os.makedirs("knowledge_base", exist_ok=True)

st.set_page_config(
    page_title="PRAHAR TEST SERIES | All-India JEE CBT & Mission JEET AI Engine",
    layout="wide"
)

if "guest_uid" not in st.session_state:
    st.session_state.guest_uid = f"aspirant_{uuid.uuid4().hex[:8]}"

if os.path.exists("prahar_logo.png"):
    st.sidebar.image("prahar_logo.png", width=160)
st.sidebar.markdown("### ⚔️ PRAHAR TEST SERIES")
st.sidebar.caption("100% Free • Zero Signup Required")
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
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }
        [data-testid="stHeader"] {
            background-color: #FFFFFF !important;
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

def render_test_tab():
    saved_tests = get_saved_test_names()
    if not saved_tests:
        st.info("No tests published yet. Click the **🔒 Faculty / Admin Studio** tab on the right to build your first JEE test paper.")
        return

    c1, c2, c3 = st.columns(3)
    student_name = c1.text_input("Your Display Name (No Signup Needed):", value="JEE Aspirant")
    selected_test = c2.selectbox("Select Free Test Paper:", saved_tests)
    ref_code = c3.text_input("Referral Code (Optional):", placeholder="e.g., YT-PRAHAR")

    display_name = student_name.strip() if student_name.strip() else "JEE Aspirant"
    auto_student_id = f"{display_name.lower().replace(' ', '_')}_{st.session_state.guest_uid}"

    exam_level, questions = load_saved_test(selected_test)
    test_slug = "".join(c if c.isalnum() else "_" for c in selected_test)

    if st.session_state.get("active_test") != selected_test:
        st.session_state.active_test = selected_test
        st.session_state.submitted = False
        st.session_state.saved_to_db = False
        st.session_state.user_answers = {}
        st.session_state.current_q = 0
        st.session_state.start_time = time.time()

    if not st.session_state.get("submitted", False):
        if not questions:
            st.warning('Please generate a fresh test in Faculty Studio.')
            return
        total_allowed_sec = len(questions) * 180
        elapsed_sec = int(time.time() - st.session_state.start_time)
        rem_sec = max(0, total_allowed_sec - elapsed_sec)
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

        n1, n2, n3 = exam_col.columns(3)
        if n1.button("⬅️ Previous", disabled=(q_idx == 0), use_container_width=True):
            st.session_state.current_q -= 1
            st.rerun()

        if n2.button("Clear Response", use_container_width=True):
            if q_idx in st.session_state.user_answers:
                del st.session_state.user_answers[q_idx]
            st.rerun()

        if q_idx < len(questions) - 1:
            if n3.button("Save & Next ➡️", type="primary", use_container_width=True):
                st.session_state.current_q += 1
                st.rerun()
        else:
            if n3.button("✅ Final Submit Test", type="primary", use_container_width=True):
                st.session_state.submitted = True
                st.rerun()

        p_box = palette_col.container(border=True)
        p_box.markdown("#### 🧭 Question Palette")
        p_box.caption("🟢 Answered  |  ⚪ Unanswered")
        p_cols = p_box.columns(4)
        for i in range(len(questions)):
            is_ans = i in st.session_state.user_answers
            label = f"🟢 {i+1}" if is_ans else f"⚪ {i+1}"
            if p_cols[i % 4].button(label, key=f"pal_{test_slug}_{i}", use_container_width=True):
                st.session_state.current_q = i
                st.rerun()

        p_box.divider()
        if p_box.button("🏁 Submit Entire Exam", type="primary", use_container_width=True):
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
            if pts == 4:
                correct_cnt += 1
            total_s += pts
            subj = q["subject"].lower()
            if subj.startswith("math"):
                math_s += pts
            elif subj.startswith("phys"):
                phys_s += pts
            else:
                chem_s += pts

    max_s = len(questions) * 4
    accuracy = round((correct_cnt / attempted * 100), 2) if attempted > 0 else 0.0

    if not st.session_state.get("saved_to_db", False):
        inserted = save_student_result(display_name, auto_student_id, ref_code, selected_test, exam_level, total_s, max_s, math_s, phys_s, chem_s, accuracy)
        st.session_state.saved_to_db = True
        if inserted:
            st.success(f"🎉 Official Score Recorded for **{display_name}**: **{total_s}/{max_s}** | Accuracy: **{accuracy}%**")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Score", f"{total_s} / {max_s}")
    m2.metric("Physics", phys_s)
    m3.metric("Chemistry", chem_s)
    m4.metric("Mathematics", math_s)
    m5.metric("Accuracy", f"{accuracy}%")

    st.divider()
    st.subheader("👨‍🏫 Mission JEET Bilingual Solution Sheets & Video Explanations")

    vid_lang = st.selectbox(
        "🌐 Choose Solution Language or Indian Sign Language (ISL) for Deaf Students:",
        list(VOICE_MAP.keys()),
        index=list(VOICE_MAP.keys()).index(selected_language),
        key="post_test_lang"
    )
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", vid_lang)[:10]

    for idx, q in enumerate(questions):
        u_ans = st.session_state.user_answers.get(idx, -1)
        c_ans = q["correct_option_index"]
        badge = "✅ Correct (+4)" if u_ans == c_ans else ("⚪ Unattempted (0)" if u_ans == -1 else "❌ Incorrect (-1)")

        exp = st.expander(f"Q{idx+1} [{q['subject']} | {q['source_tag']}] — {badge}", expanded=True)
        exp.write(f"**Question:** {q['question_text']}")
        exp.write(f"**Your Choice:** {q['options'][u_ans] if u_ans != -1 else 'Not Attempted'}")
        exp.write(f"**Correct Answer:** {q['options'][c_ans]}")

        concept_note = q.get("faculty_concept_note", "Review the core conservation laws and boundary conditions before substituting values.")
        exp.info(f"👨‍🏫 **Mission JEET Faculty Concept & Trap Alert:** {concept_note}")

        if "English" not in vid_lang or "Hinglish" in vid_lang:
            hw_en, hw_reg = exp.columns(2)
            sheet_en = render_handwritten_sheet(q["step_by_step_solution"], idx + 1, "English (Indian)", api_key)
            hw_en.image(sheet_en, caption="✍️ Solution Sheet (English)", use_container_width=True)
            sheet_reg = render_handwritten_sheet(q["step_by_step_solution"], idx + 1, vid_lang, api_key)
            hw_reg.image(sheet_reg, caption=f"✍️ Solution Sheet ({vid_lang})", use_container_width=True)
        else:
            sheet_en = render_handwritten_sheet(q["step_by_step_solution"], idx + 1, "English (Indian)", api_key)
            exp.image(sheet_en, caption="✍️ Mission JEET Handwritten Solution Sheet (English)", use_container_width=True)

        tutor_choice = exp.radio(
            f"Choose Video Explanation Mode (Q{idx+1}):",
            ["🤖 By AI MJ Tutor", "👨‍🏫 By MJ Tutor"],
            horizontal=True,
            key=f"mode_{test_slug}_{idx}"
        )

        if tutor_choice == "🤖 By AI MJ Tutor":
            cached_vid = f"pre_rendered_videos/{test_slug}_q{idx+1}_{lang_slug}.mp4"
            if os.path.exists(cached_vid):
                exp.video(cached_vid)
            elif exp.button(f"🎬 Play AI Concept + Solution ({vid_lang}) — Q{idx+1}", key=f"vid_{test_slug}_{idx}_{lang_slug}"):
                with exp:
                    render_video_section(q, idx, api_key, test_slug, vid_lang)
        else:
            faculty_clip_path = os.path.join("faculty_videos", test_slug, f"q{idx+1}.mp4")
            if os.path.exists(faculty_clip_path):
                exp.video(faculty_clip_path)
                exp.caption("👨‍🏫 Official Mission JEET Faculty Video Explanation")
            else:
                exp.info("👨‍🏫 Mission JEET Faculty video for this question will be uploaded soon. Switch to **🤖 By AI MJ Tutor** above for instant Concept + Solution clarity!")


st.title("⚔️ PRAHAR TEST SERIES | All-India JEE CBT & Mission JEET AI Engine")
st.caption("Free Zero-Signup JEE Portal • Bilingual Solutions • ISL Deaf Accessibility • AI Doubt Portal")

tab_test, tab_doubt, tab_planner, tab_rank, tab_admin = st.tabs([
    "📝 Live NTA-Style JEE Test",
    "🤖 Doubt Portal (10/Day + Vault)",
    "📅 Test Planner & Schedule",
    "🏆 All-India Rank Leaderboard",
    "🔒 Faculty / Admin Studio"
])

with tab_test:
    render_test_tab()

with tab_doubt:
    render_doubt_portal_tab(api_key, st.session_state.guest_uid, selected_language)

with tab_planner:
    render_planner_tab()

with tab_rank:
    render_rank_tab()

with tab_admin:
    render_admin_tab(api_key, ADMIN_SECRET)
