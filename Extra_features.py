import re
import json
import streamlit as st
from google import genai
from google.genai import types

def _parse_json(raw: str):
    c = raw.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', c))

def render_formula_flashcards_tab(api_key: str, selected_language: str):
    st.subheader("⚡ Quick Formula & NTA Trap Revision Flashcards")
    c1, c2 = st.columns(2)
    subj = c1.selectbox("Subject:", ["Physics", "Chemistry", "Mathematics"], key="ff_subj")
    chap = c2.text_input("Chapter Name:", value="Electrostatics & Capacitors", key="ff_chap")

    if st.button("Generate 6 High-Yield Formula & Trap Cards", type="primary", key="ff_btn") and api_key:
        with st.spinner(f"Creating flashcards in {selected_language}..."):
            client = genai.Client(api_key=api_key)
            prompt = (
                f"Create 6 JEE Main+Adv formula & NTA trap flashcards for {subj} - {chap} in {selected_language}. "
                f"Return JSON list of dicts: title, formula, nta_trap, quick_trick."
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            st.session_state["ff_cards"] = _parse_json(resp.text)

    for i, card in enumerate(st.session_state.get("ff_cards", list()), 1):
        with st.expander(f"📌 Card {i}: {card.get('title', 'Key Formula')}", expanded=(i <= 2)):
            st.info(f"**Formula / Rule:** {card.get('formula', '')}")
            st.warning(f"⚠️ **NTA Trap:** {card.get('nta_trap', '')}")
            st.success(f"💡 **Topper Trick:** {card.get('quick_trick', '')}")

def render_doubt_portal_tab(api_key: str, guest_uid: str, selected_language: str):
    st.subheader("🤖 24x7 AI Doubt Portal (10 Free Doubts/Day + Solution Vault)")
    used = st.session_state.get("doubts_used_today", 0)
    st.caption(f"Daily Quota: **{10 - used} / 10 Free Doubts Remaining** • Language: **{selected_language}**")

    doubt_txt = st.text_area("Type or paste your JEE Physics/Chemistry/Maths doubt:", key="dp_txt")
    doubt_img = st.file_uploader("Or upload question photo/screenshot:", type=["png", "jpg", "jpeg"], key="dp_img")

    if st.button("Solve My Doubt Step-by-Step", type="primary", key="dp_btn"):
        if used >= 10:
            st.error("Daily limit of 10 doubts reached! Review your saved doubts below.")
        elif not api_key or (not doubt_txt and not doubt_img):
            st.warning("Please enter a doubt or upload an image first.")
        else:
            with st.spinner(f"Mission JEET AI Tutor solving in {selected_language}..."):
                client = genai.Client(api_key=api_key)
                contents = [f"Solve this JEE doubt step-by-step in {selected_language} with final answer & trap warning:\n{doubt_txt}"]
                if doubt_img:
                    contents.append(types.Part.from_bytes(data=doubt_img.getvalue(), mime_type=doubt_img.type))
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
                st.session_state["doubts_used_today"] = used + 1
                vault = st.session_state.get("doubt_vault", list())
                vault.insert(0, {"q": doubt_txt or "Image Doubt", "a": resp.text})
                st.session_state["doubt_vault"] = vault

    for idx, item in enumerate(st.session_state.get("doubt_vault", list()), 1):
        with st.expander(f"🗂️ Saved Doubt #{idx}: {item['q'][:60]}...", expanded=(idx == 1)):
            st.markdown(item["a"])
