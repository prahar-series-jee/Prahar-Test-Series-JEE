import re, hmac, json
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
    "RANKERS27": "Rankers Hub", "TOPPER27": "Topper Notes", "KOTA27": "Kota Pulse", "ISLJEET27": "Inclusive ISL JEE"
}

def _parse_json(raw: str):
    c = raw.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', c))

def _render_solution_box(idx: int, q: dict):
    c_idx, opts, sol = q.get("correct_option_index", 0), q.get("options", list()), q.get("step_by_step_solution", "")
    ans_txt = opts[c_idx] if 0 <= c_idx < len(opts) else ""
    st.markdown(f'<div style="background:#fffdf5;border-left:5px solid #d97706;padding:12px 16px;border-radius:8px;color:#0f172a;font-family:cursive;">'
                f'<b>✍️ Topper Handwritten Notes (Q{idx+1}):</b><br>{sol}<br>'
                f'<span style="background:#dcfce7;color:#14532d;padding:2px 10px;border-radius:5px;font-weight:bold;">'
                f'Answer: ({chr(65+c_idx)}) {ans_txt}</span></div>', unsafe_allow_html=True)
    mode = st.radio("🎬 Watch Solution Video:", ["🤖 By AI Tutor", "👨‍🏫 By MJ Tutor"], horizontal=True, key=f"vm_{idx}")
    if mode == "🤖 By AI Tutor":
        safe_s = sol.replace('"', "'").replace("\n", " ")[:110]
        s1, s2 = "<" + "script>", "<" + "/script>"
        components.html(f"""<div style="background:#0f172a;border:2px solid #38bdf8;border-radius:10px;padding:10px;color:#fff;font-family:sans-serif;">
        <button id="b_{idx}" style="background:#38bdf8;color:#090d16;border:none;padding:4px 12px;border-radius:6px;font-weight:bold;">▶ Play AI Tutor Voice + Slide</button>
        <p style="margin-top:8px;color:#e2e8f0;font-size:14px;">{safe_s}...</p></div>{s1}
        document.getElementById("b_{idx}").onclick=()=>{{if("speechSynthesis" in window){{window.speechSynthesis.cancel();
        window.speechSynthesis.speak(new SpeechSynthesisUtterance("Question {idx+1}. {safe_s}. Option {chr(65+c_idx)}"));}}}};{s2}""", height=120)
    else:
        mj_url = q.get("mj_video_url") or st.session_state.get("mj_faculty_default_video", "")
        st.video(mj_url) if mj_url else st.info(f"👨‍🏫 **MJ Tutor (Mission JEET):** {sol}\n\n*(Admin can attach MJ Tutor video URL below.)*")

def render_prahar_prediction_tab(api_key: str, selected_language: str):
    st.subheader("🎯 Prahar Prediction Series (2010–2027 PYQs + Ranker Archetypes)")
    c1, c2, c3 = st.columns(3)
    subj = c1.selectbox("Subject:", ["Physics", "Chemistry", "Mathematics", "Full PCM Mix"], key="p_subj")
    diff = c2.selectbox("Difficulty:", ["Easy (JEE Main + NCERT)", "Moderate (2021-2027 NTA Shift)", "Hard (JEE Adv + Irodov/BlackBook)"], key="p_diff")
    code = c3.text_input("Creator Referral Code:", placeholder="e.g. PRAHAR27").strip().upper()
    q_count = 25 if code in CREATOR_CODES else 5
    st.success(f"Creator Code **{code}** ({CREATOR_CODES[code]}) Active! **25-Q Paper Unlocked.**") if code in CREATOR_CODES else st.info("Free Mode: **5 Predicted Questions** (Enter Creator Code for **25-Q Paper**).")

    if st.button(f"Generate {q_count}-Q Predicted Set", type="primary", key="p_gen") and api_key:
        with st.spinner(f"Running 5-Signal Prediction Engine in {selected_language}..."):
            prompt = (f"Create {q_count} original copyright-safe JEE questions for {subj} ({diff}) in {selected_language}. "
                      f"Return JSON list of dicts: tier, archetype_tag, question_text, options (4 strings), correct_option_index (0-3), step_by_step_solution.")
            resp = genai.Client(api_key=api_key).models.generate_content(
                model="gemini-3.5-flash-lite", contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            st.session_state["prahar_pred_qs"] = _parse_json(resp.text)

    for idx, q in enumerate(st.session_state.get("prahar_pred_qs", list())):
        st.markdown(f"### Q{idx+1}. [{q.get('tier','Tier A')} | {q.get('archetype_tag','PYQ Archetype')}]")
        st.markdown(q.get("question_text", ""))
        st.radio("Select Option:", q.get("options", list()), index=None, key=f"pa_{idx}")
        with st.expander("✍️ Handwritten Notes & Video Solution (By AI Tutor / By MJ Tutor)"):
            _render_solution_box(idx, q)

    with st.expander("🔒 Faculty / Admin MJ Tutor Video & PDF Linker"):
        pwd = st.text_input("Admin Password:", type="password", key="p_pwd")
        sec = st.secrets.get("ADMIN_PASSWORD", "")
        if sec and pwd and hmac.compare_digest(str(pwd), str(sec)):
            url = st.text_input("Default MJ Tutor Video URL (YouTube / MP4):")
            if url:
                st.session_state["mj_faculty_default_video"] = url
                st.success("MJ Tutor Video URL saved!")
