import os
import re
import html
import time
import uuid
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
import database as db
import ui_tabs
import theme
import prahar_prediction
import lab_3d
import extra_features as ef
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


def render_bot_shield_check(scope: str = "test") -> bool:
    if st.session_state.human_verified:
        return True
    st.info("🛡️ **Quick 1-Second JEE Anti-Bot Verification** (Protects portal 24/7 without requiring login)")
    c_cap1, c_cap2 = st.columns([2, 1])
    ans = c_cap1.radio(
        "Verify you are a JEE Aspirant: What is the derivative d/dx (x²) ?",
        ["x", "2x", "x²", "2"],
        horizontal=True,
        index=None,
        key=f"jee_bot_captcha_{scope}"
    )
    if c_cap2.button("✅ Verify & Enter", type="primary", key=f"btn_cap_{scope}"):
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
        inserted = db.save_student_result(display_name, auto_student_id, ref_code, selected_test, exam_level, total_s, max_s, math_s, phys_s, chem_s, accuracy)
        st.session_state.saved_to_db = True
        if inserted:
            st.success(f"🎉 Official Score Recorded for **{display_name}**: **{total_s}/{max_s}** | Accuracy: **{accuracy}%**")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Score", f"{total_s} / {max_s}")
    m2.metric("Physics", phys_s)
    m3.metric("Chemistry", chem_s)
    m4.metric("Mathematics", math_s)
    m5.metric("Accuracy", f"{accuracy}%")

    scorecard_bytes = ef.generate_scorecard_png(
        display_name, str(selected_test), str(exam_level), total_s, max_s, phys_s, chem_s, math_s, accuracy
    )
    st.download_button(
        label="🏅 Download Official PRAHAR Scorecard (PNG — Share on Telegram/WhatsApp)",
        data=scorecard_bytes,
        file_name=f"PRAHAR_Scorecard_{test_slug}.png",
        mime="image/png",
        type="primary"
    )

    st.divider()
    ef.render_weak_topic_diagnostic(questions, st.session_state.user_answers, api_key, selected_language)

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
            sheet_en = ui_tabs.render_handwritten_sheet(q["step_by_step_solution"], idx + 1, "English (Indian)", api_key)
            hw_en.image(sheet_en, caption="✍️ Solution Sheet (English)", use_container_width=True)
            sheet_reg = ui_tabs.render_handwritten_sheet(q["step_by_step_solution"], idx + 1, vid_lang, api_key)
            if sheet_reg is not None:
                hw_reg.image(sheet_reg, caption=f"✍️ Solution Sheet ({vid_lang})", use_container_width=True)
            else:
                hw_reg.info("Solution sheet rendered in text mode below.")
        else:
            sheet_en = ui_tabs.render_handwritten_sheet(q["step_by_step_solution"], idx + 1, "English (Indian)", api_key)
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
                    ui_tabs.render_video_section(q, idx, api_key, test_slug, vid_lang)
        else:
            faculty_clip_path = os.path.join("faculty_videos", test_slug, f"q{idx+1}.mp4")
            if os.path.exists(faculty_clip_path):
                exp.video(faculty_clip_path)
                exp.caption("👨‍🏫 Official Mission JEET Faculty Video Explanation")
            else:
                exp.info("👨‍🏫 Mission JEET Faculty video for this question will be uploaded soon. Switch to **🤖 By AI MJ Tutor** above for instant Concept + Solution clarity!")


with st.popover("💬 Ask Doubt"):
    st.markdown("### 💬 Instant JEE Doubt Solver")
    ef.render_doubt_portal_core(api_key, st.session_state.guest_uid, selected_language, key_prefix="floatpop")


st.title("⚔️ PRAHAR TEST SERIES | All-India JEE CBT & Mission JEET AI Engine")
st.caption("Free Zero-Signup JEE Portal • Bilingual Solutions • Woman ISL Interpreter • AI Doubt Portal")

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
    if render_bot_shield_check("doubt"):
        ef.render_doubt_portal_tab(api_key, st.session_state.guest_uid, selected_language)

with tab_planner:
    ui_tabs.render_planner_tab()

with tab_rank:
    ui_tabs.render_rank_tab()

with tab_admin:
    ui_tabs.render_admin_tab(api_key, ADMIN_SECRET)
