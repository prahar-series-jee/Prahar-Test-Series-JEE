import re
import hmac
import json
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

CREATOR_CODES = {
    "PRAHAR27": "Prahar Official", "MISSIONJEET": "Mission JEET", "IITBOMBAY27": "IITB Mentor",
    "IITDELHI27": "IITD Mentor", "PHYSICSLAB": "Physics Lab", "CHEMMASTER": "Chem Master",
    "MATHSWIZARD": "Maths Wizard", "IRODOVPRO": "Irodov Pro", "BLACKBOOK": "Black Book Club",
    "CHOUHAN27": "Organic Hub", "AWASTHI27": "Physical Chem", "CENGAGE27": "Cengage Rankers",
    "HCVERMA27": "HCV Concepts", "AIR100CLUB": "AIR 100 Club", "JEECRACKER": "JEE Cracker",
    "SANKALP27": "Sankalp JEE", "UDAN27": "Udaan Batch", "LAKSHYA27": "Lakshya JEE",
    "PRAYAS27": "Prayas Dropper", "ARJUNA27": "Arjuna XI", "VIJETA27": "Vijeta Crash",
    "RANKERS27": "Rankers Hub", "TOPPER27": "Topper Notes", "KOTA27": "Kota Pulse",
    "ISLJEET27": "Inclusive ISL JEE",
}

DIFFICULTY_MODES = {
    "Easy (JEE Main + NCERT)": "NCERT core concepts, direct formula application, and 2010-2027 JEE Main foundational PYQ patterns.",
    "Moderate (JEE Main + Recent Trends)": "Multi-concept 2021-2027 NTA shift patterns, numerical traps, and HC Verma / N Awasthi level rigor.",
    "Hard (JEE Advanced + Olympiad Style)": "Deep multi-chapter synthesis inspired by JEE Advanced 2010-2027, Irodov, Black Book, MS Chouhan, Cengage, and Problems Plus in IIT Mathematics.",
}

def _parse_safe_json(raw_text: str):
    fence = chr(96) * 3
    cleaned = raw_text.strip().replace(fence + "json", "").replace(fence, "").strip()
    cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
    return json.loads(cleaned)

def _render_ai_tutor_canvas(idx: int, q: dict, key_prefix: str):
    corr_idx = q.get("correct_option_index", 0)
    opts = q.get("options", [])
    corr_opt = opts[corr_idx] if 0 <= corr_idx < len(opts) else ""
    sol_text = q.get("step_by_step_solution", "")
    safe_q = q.get("question_text", "").replace('"', "'").replace("\n", " ")[:85]
    safe_s = sol_text.replace('"', "'").replace("\n", " ")[:95]
    safe_a = f"Correct Answer is Option {chr(65+corr_idx)}: {corr_opt}".replace('"', "'")[:85]
    uid = f"{key_prefix}_{idx}"
    sc_open = "<" + "script>"
    sc_close = "<" + "/script>"

    lines = [
        '<div style="background:#090d16;border:2px solid #38bdf8;border-radius:12px;padding:12px;color:#f8fafc;font-family:system-ui,sans-serif;">',
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">',
        f'<span style="color:#38bdf8;font-weight:700;font-size:13px;">🤖 AI Tutor Blackboard Video — Q{idx+1}</span>',
        f'<button id="play_{uid}" style="background:#38bdf8;color:#090d16;border:none;padding:5px 14px;border-radius:6px;font-weight:800;cursor:pointer;">▶ Play AI Video + Voice</button>',
        '</div>',
        f'<canvas id="cv_{uid}" width="680" height="185" style="width:100%;background:#0f172a;border-radius:8px;border:1px solid #1e293b;"></canvas>',
        '</div>',
        sc_open,
        '(function(){',
        f'  const c = document.getElementById("cv_{uid}");',
        '  const ctx = c.getContext("2d");',
        f'  const slides = ["STEP 1 (Problem): {safe_q}...", "STEP 2 (Logic): {safe_s}...", "STEP 3 (Answer): {safe_a}"];',
        '  let step = 0, timer = null;',
        '  function draw(s) {',
        '    ctx.fillStyle = "#0f172a"; ctx.fillRect(0, 0, c.width, c.height);',
        '    ctx.fillStyle = "#d4af37"; ctx.font = "bold 14px sans-serif";',
        f'    ctx.fillText("AI TUTOR SOLUTION • Q{idx+1} (Slide " + (s+1) + "/3)", 16, 26);',
        '    ctx.font = "14px sans-serif";',
        '    for (let i = 0; i <= s; i++) {',
        '      ctx.fillStyle = i === 2 ? "#4ade80" : "#e2e8f0";',
        '      ctx.fillText(slides[i], 16, 62 + i * 40);',
        '    }',
        '  }',
        '  draw(0);',
        f'  document.getElementById("play_{uid}").onclick = function() {{',
        '    if (timer) clearInterval(timer);',
        '    step = 0; draw(0);',
        '    if ("speechSynthesis" in window) {',
        '      window.speechSynthesis.cancel();',
        f'      const u = new SpeechSynthesisUtterance("Question {idx+1} solution. {safe_s}. {safe_a}");',
        '      u.rate = 0.95; window.speechSynthesis.speak(u);',
        '    }',
        '    timer = setInterval(() => { step++; if (step < slides.length) draw(step); else clearInterval(timer); }, 2400);',
        '  };',
        '})();',
        sc_close,
    ]
    components.html("\n".join(lines), height=250)

def _render_dual_video_and_notes(idx: int, q: dict, key_prefix: str):
    corr_idx = q.get("correct_option_index", 0)
    opts = q.get("options", [])
    corr_opt = opts[corr_idx] if 0 <= corr_idx < len(opts) else ""
    sol_text = q.get("step_by_step_solution", "")

    notes_html = (
        '<div style="background:#fffdf5;border-left:5px solid #d97706;border-radius:10px;padding:14px 18px;'
        'margin:8px 0;color:#1e293b;font-family:\'Comic Sans MS\',\'Segoe Print\',cursive,sans-serif;'
        'background-image:repeating-linear-gradient(#fffdf5 0px,#fffdf5 27px,#e2e8f0 28px);line-height:28px;">'
        f'<div style="font-weight:800;color:#b45309;font-size:15px;">✍️ Topper Handwritten Solution Notes — Q{idx+1}</div>'
        f'<div style="margin-top:4px;font-size:14.5px;color:#0f172a;"><b>Step-by-Step Derivation:</b> {sol_text}</div>'
        f'<div style="margin-top:8px;display:inline-block;border:2px solid #15803d;background:#dcfce7;color:#14532d;padding:2px 12px;border-radius:6px;font-weight:800;">'
        f'Final Answer: Option ({chr(65+corr_idx)}) — {corr_opt}</div>'
        '</div>'
    )
    st.markdown(notes_html, unsafe_allow_html=True)

    tutor_mode = st.radio(
        "🎬 Watch Solution Video:",
        ["🤖 By AI Tutor (Animated Blackboard + Voice)", "👨‍🏫 By MJ Tutor (Mission JEET Faculty Video)"],
        horizontal=True,
        key=f"{key_prefix}_vid_mode_{idx}",
    )

    if tutor_mode.startswith("🤖"):
        _render_ai_tutor_canvas(idx, q, key_prefix)
    else:
        mj_url = q.get("mj_video_url") or st.session_state.get("mj_faculty_default_video", "")
        if mj_url:
            st.video(mj_url)
        else:
            st.info(
                f"👨‍🏫 **MJ Tutor Official Explanation (Mission JEET):**\n\n"
                f"**Key Concept Breakdown:** {sol_text}\n\n"
                f"*(Faculty/Admin can attach direct Mission JEET YouTube/MP4 lecture links below.)*"
            )

def _generate_predicted_questions(api_key: str, subject: str, diff_label: str, count: int, lang: str) -> list:
    client = genai.Client(api_key=api_key)
    prompt = (
        f"You are Senior Mission JEET Faculty creating {count} 100% original, copyright-safe predicted JEE questions "
        f"(never copy verbatim text from copyrighted books; synthesize fresh problems matching their exact conceptual depth).\n"
        f"Subject: {subject} | Difficulty: {diff_label} ({DIFFICULTY_MODES[diff_label]}) | Language: {lang}\n"
        f"Weight each question using our 5-Signal Prediction Engine (PYQ Recurrence 2010-2027, Syllabus Weightage, "
        f"NTA/JEE Adv Trend Shift, Ranker Book Depth, Multi-Concept Trap Density) into Tier A (90%+), Tier B (75-89%), or Tier C (60-74%).\n"
        f"Return ONLY a valid JSON list of {count} objects with keys: "
        f"subject, tier, prediction_score, archetype_tag, question_text, options (list of 4 strings), correct_option_index (0-3), step_by_step_solution."
    )
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return _parse_safe_json(resp.text)

def _render_question_card(idx: int, q: dict):
    tier = q.get("tier", "Tier A")
    badge = "🔥 TIER A (90%+)" if "A" in tier else ("⚡ TIER B (75-89%)" if "B" in tier else "🎯 TIER C (60-74%)")
    st.markdown(f"### Q{idx+1}. [{badge} | {q.get('archetype_tag', 'PYQ + Ranker Archetype')}]")
    st.markdown(q.get("question_text", ""))
    st.radio("Choose Answer:", q.get("options", []), index=None, key=f"pred_ans_{idx}")
    with st.expander("✍️ View Handwritten Notes & Solution Video (AI Tutor / MJ Tutor)"):
        _render_dual_video_and_notes(idx, q, key_prefix="pred")

def render_prahar_prediction_tab(api_key: str, selected_language: str):
    st.subheader("🎯 Prahar Prediction Series (2010–2027 PYQs + Ranker Book Archetypes)")
    st.caption("5-Signal AI Prediction Engine • Copyright-Safe Original Archetypes • Handwritten Notes + Dual Video Tutor")

    c1, c2, c3 = st.columns(3)
    subject = c1.selectbox("Subject:", ["Physics", "Chemistry", "Mathematics", "Full PCM Mix"], key="pred_subj")
    diff_label = c2.selectbox("Difficulty Level:", list(DIFFICULTY_MODES.keys()), key="pred_diff")
    ref_code = c3.text_input("Creator Referral Code (Unlocks 25-Q Paper):", placeholder="e.g. PRAHAR27").strip().upper()

    unlocked_creator = CREATOR_CODES.get(ref_code)
    q_count = 25 if unlocked_creator else 5
    if unlocked_creator:
        st.success(f"Creator Code **{ref_code}** ({unlocked_creator}) Active! Full **25-Question Predicted Paper** Unlocked.")
    else:
        st.info("Free Preview Mode: **5 High-Probability Questions** (Enter any of the 25 Creator Codes above to unlock a full **25-Q Predicted Paper**).")

    if st.button(f"Generate {q_count}-Question Prahar Predicted Set", type="primary", key="btn_gen_pred"):
        if not api_key:
            st.error("API key missing.")
            return
        with st.spinner(f"Running 5-Signal Prediction Engine ({diff_label}) in {selected_language}..."):
            try:
                st.session_state["prahar_pred_qs"] = _generate_predicted_questions(api_key, subject, diff_label, q_count, selected_language)
            except Exception as err:
