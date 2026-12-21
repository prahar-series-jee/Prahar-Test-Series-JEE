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
    html_parts = [
        '<div style="background:linear-gradient(135deg,#0B132B,#1E293B);border:2px solid #D4AF37;border-radius:12px;padding:12px 16px;color:#F8FAFC;font-family:system-ui,sans-serif;">',
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">',
        f'<span style="color:#FACC15;font-weight:700;font-size:13px;">🎯 NEXT EXAM: {exam_badge}</span>',
        '<span id="jee-timer" style="font-size:18px;font-weight:800;color:#4ADE80;letter-spacing:0.5px;">Loading timer...</span>',
        '</div>',
        f'<div style="margin-top:6px;font-size:12.5px;color:#E2E8F0;font-style:italic;">💡 Daily Motivation: "{quote_today}"</div>',
        '</div>',
        '<script>',
        f'const targetTime = new Date("{target_iso}").getTime();',
        'function updateClock() {',
        '  const now = new Date().getTime();',
        '  const diff = Math.max(0, targetTime - now);',
        '  const days = Math.floor(diff / (1000 * 60 * 60 * 24));',
        '  const hours = Math.floor((diff / (1000 * 60 * 60)) % 24);',
        '  const mins = Math.floor((diff / (1000 * 60)) % 60);',
        '  const secs = Math.floor((diff / 1000) % 60);',
        '  document.getElementById("jee-timer").innerText = days + "d : " + String(hours).padStart(2,"0") + "h : " + String(mins).padStart(2,"0") + "m : " + String(secs).padStart(2,"0") + "s";',
        '}',
        'updateClock();',
        'setInterval(updateClock, 1000);',
        '</script>',
    ]
    components.html("\n".join(html_parts), height=96)

def render_bot_shield_check(location: str = "test") -> bool:
    if st.session_state.human_verified:
        return True
    if "bot_q_idx" not in st.session_state:
        st.session_state.bot_q_idx = random.randrange(len(BOT_CHALLENGES))
    q_prompt, q_opts, q_ans = BOT_CHALLENGES[st.session_state.bot_q_idx]
    st.info("🛡️ **Quick 1-Second JEE Anti-Bot Verification** (Refreshes automatically on every page load)")
    c_cap1, c_cap2 = st.columns([2.2, 1])
    ans = c_cap1.radio(
        q_prompt,
        q_opts,
        horizontal=True,
        index=None,
        key=f"jee_bot_captcha_{location}_{st.session_state.bot_q_idx}",
    )
    if c_cap2.button("✅ Verify & Enter", type="primary", key=f"btn_bot_verify_{location}"):
        if ans == q_ans:
            st.session_state.human_verified = True
            st.rerun()
        else:
            st.error("Incorrect! Try again or refresh for a new question.")
    return False

def parse_safe_json(raw_text: str):
    fence = chr(96) * 3
    cleaned = raw_text.strip().replace(fence + "json", "").replace(fence, "").strip()
    cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
    return json.loads(cleaned)

def render_handwritten_and_video_solution(idx: int, q: dict, user_ans_idx):
    corr_idx = q.get("correct_option_index", 0)
    opts = q.get("options", [])
    corr_opt = opts[corr_idx] if 0 <= corr_idx < len(opts) else ""
    sol_text = q.get("step_by_step_solution", "Apply standard JEE concept and substitute given values.")
    q_title = q.get("question_text", "")[:90]

    # 1. Handwritten-Style Topper Solution Notes Card
    notes_html = (
        '<div style="background:#fffdf5;border-left:5px solid #d97706;border-radius:10px;padding:16px 20px;'
        'margin:10px 0;color:#1e293b;font-family:\'Comic Sans MS\',\'Segoe Print\',cursive,sans-serif;'
        'box-shadow:0 4px 12px rgba(0,0,0,0.18);background-image:repeating-linear-gradient(#fffdf5 0px,#fffdf5 27px,#e2e8f0 28px);line-height:28px;">'
        f'<div style="font-weight:800;color:#b45309;font-size:15px;">✍️ Topper Handwritten Solution Notes — Q{idx+1}</div>'
        f'<div style="margin-top:4px;font-size:14.5px;color:#0f172a;"><b>Given & Concept:</b> {sol_text}</div>'
        f'<div style="margin-top:8px;display:inline-block;border:2px solid #15803d;background:#dcfce7;color:#14532d;padding:2px 12px;border-radius:6px;font-weight:800;">'
        f'Final Answer: Option ({chr(65+corr_idx)}) — {corr_opt}</div>'
        '</div>'
    )
    st.markdown(notes_html, unsafe_allow_html=True)

    # 2. Animated Blackboard Solution Video Player + Audio Narration
    safe_q = q.get("question_text", "").replace('"', "'").replace("\n", " ")
    safe_s = sol_text.replace('"', "'").replace("\n", " ")
    safe_a = f"Correct Answer is Option {chr(65+corr_idx)}: {corr_opt}".replace('"', "'")
    video_html = "\n".join([
        '<div style="background:#090d16;border:2px solid #38bdf8;border-radius:12px;padding:12px;color:#f8fafc;font-family:system-ui,sans-serif;">',
        f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">',
        f'<span style="color:#38bdf8;font-weight:700;font-size:13px;">🎬 Animated Blackboard Video Solution — Q{idx+1}</span>',
        f'<button id="playVid_{idx}" style="background:#38bdf8;color:#090d16;border:none;padding:5px 14px;border-radius:6px;font-weight:800;cursor:pointer;">▶ Play Video + Voice</button>',
        '</div>',
        f'<canvas id="vidCanvas_{idx}" width="680" height="190" style="width:100%;background:#0f172a;border-radius:8px;border:1px solid #1e293b;"></canvas>',
        '</div>',
        '<script>',
        '(function(){',
        f'  const c = document.getElementById("vidCanvas_{idx}");',
        '  const ctx = c.getContext("2d");',
        f'  const lines = ["STEP 1 (Question): {safe_q[:85]}...", "STEP 2 (Method): {safe_s[:95]}...", "STEP 3 (Result): {safe_a[:85]}"];',
        '  let step = 0, timer = null;',
        '  function drawFrame(s) {',
        '    ctx.fillStyle = "#0f172a"; ctx.fillRect(0, 0, c.width, c.height);',
        '    ctx.fillStyle = "#d4af37"; ctx.font = "bold 14px sans-serif";',
        f'    ctx.fillText("PRAHAR VIDEO SOLUTION • Q{idx+1} (Slide " + (s+1) + "/3)", 16, 26);',
        '    ctx.fillStyle = "#f8fafc"; ctx.font = "14px sans-serif";',
        '    for (let i = 0; i <= s; i++) {',
        '      ctx.fillStyle = i === 2 ? "#4ade80" : "#e2e8f0";',
        '      ctx.fillText(lines[i], 16, 64 + i * 42);',
        '    }',
        '  }',
        '  drawFrame(0);',
        f'  document.getElementById("playVid_{idx}").onclick = function() {{',
        '    if (timer) clearInterval(timer);',
        '    step = 0; drawFrame(0);',
        '    if ("speechSynthesis" in window) {',
        '      window.speechSynthesis.cancel();',
        f'      const u = new SpeechSynthesisUtterance("Question {idx+1} solution. {safe_s}. {safe_a}");',
        '      u.rate = 0.95; window.speechSynthesis.speak(u);',
        '    }',
        '    timer = setInterval(() => {',
        '      step++;',
        '      if (step < lines.length) { drawFrame(step); } else { clearInterval(timer); }',
        '    }, 2400);',
        '  };',
        '})();',
        '</script>',
    ])
    components.html(video_html, height=255)


def render_test_tab():
    if not render_bot_shield_check("test"):
        return

    saved_tests = db.get_saved_test_names() if hasattr(db, "get_saved_test_names") else []
    pre_names = list(PREPREPARED_TESTS.keys())
    ai_names = ["⚡ Instant AI JEE Main PCM Mock (Live)", "🔥 Instant AI JEE Advanced Mock (Live)"]
    test_choices = pre_names + saved_tests + ai_names

    c1, c2, c3 = st.columns(3)
    raw_name = c1.text_input("Your Display Name (No Signup Needed):", value="JEE Aspirant")
    selected_test = c2.selectbox("Select Free Test Paper:", test_choices)
    q_num_choice = c3.selectbox("AI Questions Count (For AI Live Tests):", [5, 10, 25], index=0)

    if st.button("🚀 Start Free JEE Mock Test", type="primary"):
        st.session_state["active_test_name"] = selected_test
        st.session_state["active_student_name"] = raw_name.strip() or "JEE Aspirant"
        st.session_state["cbt_current_q"] = 0
        st.session_state["cbt_answers"] = {}
        st.session_state["cbt_review"] = set()
        st.session_state["cbt_submitted"] = False

        if selected_test in PREPREPARED_TESTS:
            qs = PREPREPARED_TESTS[selected_test]
        elif hasattr(db, "get_test_questions") and selected_test in saved_tests:
            qs = db.get_test_questions(selected_test) or []
        else:
            qs = []
            if api_key:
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
    if not questions:
        return

    if "cbt_current_q" not in st.session_state:
        st.session_state["cbt_current_q"] = 0
    if "cbt_answers" not in st.session_state:
        st.session_state["cbt_answers"] = {}
    if "cbt_review" not in st.session_state:
        st.session_state["cbt_review"] = set()

    cur_idx = min(st.session_state["cbt_current_q"], len(questions) - 1)
    user_answers = st.session_state["cbt_answers"]
    review_set = st.session_state["cbt_review"]

    st.markdown(f"### 📝 {st.session_state.get('active_test_name')} — NTA CBT Interface")

    # Left: Active Question Area | Right: NTA Question Palette
    col_q, col_pal = st.columns([2.5, 1])

    with col_q:
        q = questions[cur_idx]
        opts = q.get("options", [])
        st.markdown(f"#### Question {cur_idx + 1} of {len(questions)}")
        st.info(q.get("question_text", ""))

        prev_choice_idx = user_answers.get(cur_idx, None)
        choice = st.radio(
            "Choose One Option (+4 Correct / -1 Incorrect):",
            opts,
            index=prev_choice_idx,
            key=f"cbt_radio_{st.session_state.get('active_test_name')}_{cur_idx}",
        )
        if choice is not None:
            user_answers[cur_idx] = opts.index(choice)

        b1, b2, b3, b4 = st.columns(4)
        if b1.button("⬅️ Previous", disabled=(cur_idx == 0)):
            st.session_state["cbt_current_q"] = cur_idx - 1
            st.rerun()
        if b2.button("🟣 Mark Review"):
            if cur_idx in review_set:
                review_set.remove(cur_idx)
            else:
                review_set.add(cur_idx)
            st.rerun()
        if b3.button("🧹 Clear"):
            user_answers.pop(cur_idx, None)
            st.rerun()
        if b4.button("Save & Next ➡️", type="primary", disabled=(cur_idx >= len(questions) - 1)):
            st.session_state["cbt_current_q"] = cur_idx + 1
            st.rerun()

    with col_pal:
        st.markdown("#### 🧭 Question Palette")
        answered_cnt = len(user_answers)
        review_cnt = len(review_set)
        unans_cnt = len(questions) - answered_cnt
        st.caption(f"🟢 Answered: **{answered_cnt}** | 🟣 Review: **{review_cnt}** | ⚪ Left: **{unans_cnt}**")

        pal_cols = st.columns(4)
        for i in range(len(questions)):
            if i in review_set:
                label = f"🟣 {i+1}"
            elif i in user_answers:
                label = f"🟢 {i+1}"
            else:
                label = f"⚪ {i+1}"
            if pal_cols[i % 4].button(label, key=f"pal_btn_{i}"):
                st.session_state["cbt_current_q"] = i
                st.rerun()

        st.markdown("---")
        if st.button("✅ Submit Full Test", type="primary", key="btn_submit_cbt"):
            st.session_state["cbt_submitted"] = True
    if st.session_state.get("cbt_submitted"):
        render_submitted_results(questions, user_answers)

def render_submitted_results(questions, user_answers):
    score = sum(4 if user_answers.get(i) == q.get("correct_option_index") else (-1 if i in user_answers else 0) for i, q in enumerate(questions))
    st.success(f"🎉 Test Submitted! **{st.session_state.get('active_student_name')}**, Your Score: **{score} / {len(questions)*4}**")
    st.markdown("### 📚 Detailed Handwritten Notes & Video Explanations")
    for idx, q in enumerate(questions):
        with st.expander(f"Q{idx+1} — View Handwritten Notes & Video Solution", expanded=(idx == 0)):
            render_handwritten_and_video_solution(idx, q, user_answers.get(idx))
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
    if render_bot_shield_check("doubt"):
        ef.render_doubt_portal_tab(api_key, st.session_state.guest_uid, selected_language)

with tab_planner:
    ui_tabs.render_planner_tab()

with tab_rank:
    ui_tabs.render_rank_tab()

with tab_admin:
    ui_tabs.render_admin_tab(api_key, ADMIN_SECRET)
