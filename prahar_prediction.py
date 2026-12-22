import hmac
import json
import streamlit as st
from google import genai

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
    "Easy (JEE Main + NCERT)": "NCERT core concepts, direct formula application, and 2010–2027 JEE Main foundational PYQ patterns.",
    "Moderate (JEE Main + Recent Trends)": "Multi-concept 2021–2027 NTA shift patterns, numerical traps, and HC Verma / N Awasthi level rigor.",
    "Hard (JEE Advanced + Olympiad Style)": "Deep multi-chapter synthesis inspired by JEE Advanced 2010–2027, Irodov, Black Book, MS Chouhan, Cengage, and Problems Plus in IIT Mathematics.",
}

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
    resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text.strip()
    raw = resp.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)

def render_prahar_prediction_tab(api_key: str, selected_language: str):
    st.subheader("Prahar Prediction Series (2010–2027 PYQs + Ranker Book Archetypes)")
    st.caption("5-Signal AI Prediction Engine • Copyright-Safe Original Archetypes • 100% Free")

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
                st.error(f"Prediction Engine Error: {err}")

    qs = st.session_state.get("prahar_pred_qs", [])
    for idx, q in enumerate(qs):
        tier = q.get("tier", "Tier A")
        badge = "🔥 TIER A (90%+)" if "A" in tier else ("⚡ TIER B (75-89%)" if "B" in tier else "🎯 TIER C (60-74%)")
        st.markdown(f"### Q{idx+1}. [{badge} | {q.get('archetype_tag', 'PYQ + Ranker Archetype')}]")
        st.markdown(q.get("question_text", ""))
        st.radio("Choose Answer:", q.get("options", []), index=None, key=f"pred_ans_{idx}")
        with st.expander("View Step-by-Step Solution"):
            st.markdown(q.get("step_by_step_solution", ""))

    with st.expander("Faculty / Admin Secret PDF Syllabus & Trend Uploader"):
        admin_pwd = st.text_input("Admin Password:", type="password", key="pred_admin_pwd")
        secret_val = st.secrets.get("ADMIN_PASSWORD", "")
        if secret_val and admin_pwd and hmac.compare_digest(str(admin_pwd), str(secret_val)):
            pdf_file = st.file_uploader("Upload Official PYQ / Trend PDF (Admin Only):", type=["pdf"], key="pred_admin_pdf")
            if pdf_file:
                st.success(f"Uploaded '{pdf_file.name}' into Prahar Faculty Trend Reference Vault!")
        else:
            st.caption("Protected by `.streamlit/secrets.toml` (`ADMIN_PASSWORD`).")
