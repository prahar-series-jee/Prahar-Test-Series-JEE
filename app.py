import re
import json
import uuid
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Prahar Test Series 2027 | Mission JEET", page_icon="🎯", layout="wide")

st.markdown("""<style>
.stApp { background-color: #0b132b; color: #f8fafc; }
h1, h2, h3 { color: #d4af37 !important; }
</style>""", unsafe_allow_html=True)

if "guest_uid" not in st.session_state:
    st.session_state["guest_uid"] = f"PRAHAR-{uuid.uuid4().hex[:6].upper()}"

api_key = st.secrets.get("GEMINI_API_KEY", "")

with st.sidebar:
    st.markdown("## 🎯 PRAHAR TEST SERIES")
    st.caption("Mission JEET • All-India JEE 2027 Portal")
    st.info(f"🆔 Student ID: **{st.session_state['guest_uid']}**")
    lang = st.selectbox("🌐 Medium / Language:", [
        "English", "Hindi", "Hinglish", "Marathi", "Bengali", "Tamil",
        "Telugu", "Gujarati", "Kannada", "Malayalam", "Punjabi", "Odia"
    ])
    isl_mode = st.toggle("🤟 Indian Sign Language (ISL) Visual Gloss")

st.title("🎯 PRAHAR TEST SERIES 2027 — Mission JEET")
st.caption("All-India JEE Main & Advanced CBT Portal • 2010–2027 PYQ Intelligence • AI + MJ Tutor Solutions")

tabs = st.tabs([
    "📝 Live JEE Mock Test",
    "🎯 Prahar Prediction Series",
    "🧊 3D Concept Lab",
    "⚡ Quick Formula & Trap Revision",
    "🤖 Doubt Portal",
    "📅 2027 Test Calendar",
    "🏆 All-India Rank Leaderboard",
    "🔒 Faculty / Admin Studio",
])

with tabs[0]:
    st.subheader("📝 All-India JEE CBT Mock Test (300 Marks • +4 / -1)")
    c1, c2 = st.columns(2)
    exam = c1.selectbox("Exam Mode:", ["JEE Main (90 Qs / 300 Marks)", "JEE Advanced (Paper 1 & 2)"], key="m_ex")
    subj = c2.selectbox("Subject:", ["Physics", "Chemistry", "Mathematics", "Full PCM"], key="m_su")

        if st.button("🚀 Start Live CBT Mock Question Set", type="primary", key="m_go") and api_key:
        with st.spinner(f"Generating NTA-pattern {subj} paper in {lang}..."):
            from gemini_helper import ask_gemini
            prompt = (
                f"Create 5 original {exam} {subj} questions in {lang}. "
                f"Return JSON list of dicts: question_text, options (4 strings), correct_option_index (0-3), step_by_step_solution."
            )
            st.session_state["mock_qs"] = ask_gemini(api_key, prompt, json_mode=True)
        resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            cleaned = resp.text.strip().replace("```json", "").replace("```", "").strip()
            cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
            st.session_state["mock_qs"] = json.loads(cleaned)

    for i, q in enumerate(st.session_state.get("mock_qs", list())):
        st.markdown(f"**Q{i+1}.** {q.get('question_text', '')}")
        pick = st.radio("Select:", q.get("options", list()), index=None, key=f"mq_{i}")
        with st.expander("✍️ View Handwritten Notes & Video Solution"):
            from prahar_prediction import _render_solution_box
            _render_solution_box(i + 100, q)
        if pick:
            chosen_idx = q.get("options", list()).index(pick)
            if chosen_idx != q.get("correct_option_index", 0):
                from lab_3d import render_wrong_answer_and_practice
                render_wrong_answer_and_practice(q, chosen_idx, api_key, lang, f"mk_{i}")

with tabs[1]:
    try:
        from prahar_prediction import render_prahar_prediction_tab
        render_prahar_prediction_tab(api_key, lang)
    except Exception as e:
        st.error(f"Prediction Tab Error: {e}")

with tabs[2]:
    try:
        from lab_3d import render_3d_lab_tab
        render_3d_lab_tab(api_key, lang)
    except Exception as e:
        st.error(f"3D Lab Error: {e}")

with tabs[3]:
    try:
        from extra_features import render_formula_flashcards_tab
        render_formula_flashcards_tab(api_key, lang)
    except Exception as e:
        st.error(f"Formula Tab Error: {e}")

with tabs[4]:
    try:
        from extra_features import render_doubt_portal_tab
        render_doubt_portal_tab(api_key, st.session_state["guest_uid"], lang)
    except Exception as e:
        st.error(f"Doubt Portal Error: {e}")

with tabs[5]:
    try:
        from ui_tabs import render_calendar_tab
        render_calendar_tab()
    except Exception as e:
        st.error(f"Calendar Error: {e}")

with tabs[6]:
    try:
        from ui_tabs import render_leaderboard_tab
        render_leaderboard_tab(st.session_state["guest_uid"])
    except Exception as e:
        st.error(f"Leaderboard Error: {e}")

with tabs[7]:
    try:
        from ui_tabs import render_admin_studio_tab
        render_admin_studio_tab(api_key)
    except Exception as e:
        st.error(f"Admin Studio Error: {e}")
