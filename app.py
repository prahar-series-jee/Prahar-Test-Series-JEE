import uuid
import streamlit as st
from gemini_helper import ask_gemini
from cbt_engine import render_sidebar_countdown_and_quests, render_live_cbt_timer, render_nta_status_palette

st.set_page_config(page_title="Prahar Test Series 2027 | Mission JEET", page_icon="🎯", layout="wide")

if "guest_uid" not in st.session_state:
    st.session_state["guest_uid"] = f"PRAHAR-{uuid.uuid4().hex[:6].upper()}"

api_key = st.secrets.get("GEMINI_API_KEY", "")

with st.sidebar:
    st.markdown("## 🎯 PRAHAR TEST SERIES")
    st.caption("Mission JEET • All-India JEE 2027 Portal")
    st.info(f"🆔 Student ID: **{st.session_state['guest_uid']}**")
    render_sidebar_countdown_and_quests()
    lang = st.selectbox("🌐 Medium / Language:", [
        "English", "Hindi", "Hinglish", "Marathi", "Bengali", "Tamil",
        "Telugu", "Gujarati", "Kannada", "Malayalam", "Punjabi", "Odia"
    ])
    isl_mode = st.toggle("🤟 Indian Sign Language (ISL) Visual Gloss")

st.title("🎯 PRAHAR TEST SERIES 2027 — Mission JEET")
st.caption("All-India JEE Main & Advanced CBT Portal • 2010–2027 PYQ Intelligence • AI + MJ Tutor Solutions")

tabs = st.tabs([
    "📝 Live JEE Mock Test", "🎯 Prahar Prediction Series", "🧊 3D Concept Lab",
    "⚡ Quick Formula & Trap Revision", "🤖 Doubt Portal", "📅 2027 Test Calendar",
    "🏆 All-India Rank Leaderboard", "🔒 Faculty / Admin Studio",
])

with tabs[0]:
    st.subheader("📝 All-India JEE CBT Mock Test (+4 / -1)")
    render_live_cbt_timer(180)
    c1, c2 = st.columns(2)
    exam = c1.selectbox("Exam Mode:", ["JEE Main (90 Qs / 300 Marks)", "JEE Advanced (Paper 1 & 2)"], key="m_ex")
    subj = c2.selectbox("Subject:", ["Physics", "Chemistry", "Mathematics", "Full PCM"], key="m_su")

    if st.button("🚀 Start Live CBT Mock Question Set", type="primary", key="m_go") and api_key:
        with st.spinner(f"Generating NTA-pattern {subj} paper in {lang}..."):
            prompt = (
                f"Create 5 original {exam} {subj} questions in {lang}. "
                f"Return JSON list of dicts: question_text, options (4 strings), correct_option_index (0-3), step_by_step_solution."
            )
            st.session_state["mock_qs"] = ask_gemini(api_key, prompt, json_mode=True)

    qs = st.session_state.get("mock_qs", list())
    if qs:
        score, corr, wrong = render_nta_status_palette(qs)
        for i, q in enumerate(qs):
            st.session_state[f"vis_{i}"] = True
            st.markdown(f"**Q{i+1}.** {q.get('question_text', '')}")
            pick = st.radio("Select Answer:", q.get("options", list()), index=None, key=f"mq_{i}")
            st.checkbox("🟪 Mark for Review", key=f"rev_{i}")
            with st.expander("✍️ View Handwritten Notes & Video Solution"):
                from prahar_prediction import _render_solution_box
                _render_solution_box(i + 100, q)
            if pick and q.get("options", list()).index(pick) != q.get("correct_option_index", 0):
                from lab_3d import render_wrong_answer_and_practice
                render_wrong_answer_and_practice(q, q.get("options", list()).index(pick), api_key, lang, f"mk_{i}")
        if st.button("📊 Submit Test & View Final Scorecard", type="primary", key="sub_mock"):
            st.success(f"🎯 **Final Score: {score} / {len(qs)*4}** | ✅ Correct: **{corr}** | ❌ Wrong: **{wrong}**")

with tabs[1]:
    from prahar_prediction import render_prahar_prediction_tab
    render_prahar_prediction_tab(api_key, lang)

with tabs[2]:
    from lab_3d import render_3d_lab_tab
    render_3d_lab_tab(api_key, lang)

with tabs[3]:
    from extra_features import render_formula_flashcards_tab
    render_formula_flashcards_tab(api_key, lang)

with tabs[4]:
    from extra_features import render_doubt_portal_tab
    render_doubt_portal_tab(api_key, st.session_state["guest_uid"], lang)

with tabs[5]:
    from ui_tabs import render_calendar_tab
    render_calendar_tab()

with tabs[6]:
    from ui_tabs import render_leaderboard_tab
    render_leaderboard_tab(st.session_state["guest_uid"])

with tabs[7]:
    from ui_tabs import render_admin_studio_tab
    render_admin_studio_tab(api_key)
