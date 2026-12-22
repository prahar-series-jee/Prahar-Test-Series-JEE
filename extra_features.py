import io
import re
import html
import time
from datetime import datetime
import streamlit as st
from PIL import Image as PILImage, ImageDraw
from google import genai
from database import get_doubt_status, increment_doubt_usage, unlock_doubt_vault_today

def sanitize_text(raw: str, max_len: int = 800) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]*?>", "", str(raw)).strip()
    return html.escape(cleaned)[:max_len]

def validate_safe_image(uploaded_file, max_mb: int = 5):
    if uploaded_file is None:
        return None
    if uploaded_file.size > max_mb * 1024 * 1024:
        raise ValueError(f"Image exceeds {max_mb} MB security limit.")
    img = PILImage.open(uploaded_file)
    img.verify()
    uploaded_file.seek(0)
    safe_img = PILImage.open(uploaded_file).convert("RGB")
    safe_img.thumbnail((1600, 1600))
    return safe_img

def generate_scorecard_png(student_name: str, test_name: str, exam_level: str, total_s: int, max_s: int, phys_s: int, chem_s: int, math_s: int, accuracy: float) -> bytes:
    img = PILImage.new("RGB", (900, 500), color=(11, 19, 43))
    draw = ImageDraw.Draw(img)
    draw.rectangle((14, 14, 886, 486), outline=(212, 175, 55), width=4)
    draw.rectangle((26, 26, 874, 108), fill=(28, 37, 65), outline=(212, 175, 55), width=2)
    draw.text((48, 42), "PRAHAR TEST SERIES  |  OFFICIAL JEE SCORECARD", fill=(212, 175, 55))
    draw.text((48, 74), f"Mission JEET All-India CBT Engine  •  Pattern: {exam_level}", fill=(226, 232, 240))
    draw.text((48, 134), f"CANDIDATE NAME:  {student_name.upper()}", fill=(255, 255, 255))
    draw.text((48, 166), f"EXAMINATION:     {test_name[:52]}", fill=(148, 163, 184))
    draw.text((48, 198), f"ISSUED ON:       {datetime.now().strftime('%d %b %Y')}", fill=(148, 163, 184))
    cards = [
        ("TOTAL SCORE", f"{total_s} / {max_s}", (74, 222, 128)),
        ("ACCURACY", f"{accuracy}%", (212, 175, 55)),
        ("PHYSICS", str(phys_s), (96, 165, 250)),
        ("CHEMISTRY", str(chem_s), (244, 114, 182)),
        ("MATHEMATICS", str(math_s), (251, 191, 36)),
    ]
    for i, (label, val, col) in enumerate(cards):
        x0 = 44 + i * 166
        draw.rectangle((x0, 248, x0 + 152, 372), fill=(20, 29, 54), outline=col, width=2)
        draw.text((x0 + 14, 268), label, fill=(203, 213, 225))
        draw.text((x0 + 14, 312), val, fill=col)
    draw.line((44, 412, 856, 412), fill=(212, 175, 55), width=1)
    draw.text((48, 434), "Verified Digital Scorecard  •  100% Free Inclusive JEE Portal", fill=(148, 163, 184))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def render_weak_topic_diagnostic(questions: list, user_answers: dict, api_key: str, selected_language: str):
    st.subheader("🧠 Smart Weak-Topic Diagnostic & 7-Day Mission JEET Revision Plan")
    weak_items = [
        f"Q{idx+1} [{q['subject']} | {q['source_tag']}]: {q['question_text'][:120]}"
        for idx, q in enumerate(questions) if user_answers.get(idx, -1) != q["correct_option_index"]
    ]
    if not weak_items:
        st.success("🏆 **100% Accuracy!** Every single question solved correctly!")
        return
    st.warning(f"📌 Found **{len(weak_items)} question(s)** to strengthen:")
    for item in weak_items[:6]:
        st.markdown(f"- {item}")
    diag_key = f"diag_plan_{len(weak_items)}_{selected_language}"
    if diag_key in st.session_state:
        st.markdown(st.session_state[diag_key])
        return
    if st.button("✨ Generate Personalized 7-Day Revision Plan", key="btn_gen_weak_plan") and api_key:
        with st.spinner("Building your 7-day revision plan..."):
            client = genai.Client(api_key=api_key)
            prompt = f"Senior Mission JEET Faculty mentoring a JEE student in {selected_language}. Missed questions:\n" + "\n".join(weak_items[:8]) + "\nGive Top 3 Weak Concepts and a 7-Day Revision Plan."
            for m in ("gemini-2.5-flash", "gemini-2.0-flash"):
                try:
                    st.session_state[diag_key] = client.models.generate_content(model=m, contents=prompt).text
                    st.markdown(st.session_state[diag_key])
                    break
                except Exception:
                    continue

def render_formula_flashcards_tab(api_key: str, selected_language: str):
    st.subheader("⚡ Quick JEE Formula, Exception & NTA Trap Flashcards")
    chapters = {
        "Physics": ("Rotational Motion", "Electrostatics & Gauss Law", "Current Electricity", "Magnetism & EMI", "Ray & Wave Optics", "Modern Physics"),
        "Chemistry": ("General Organic Chemistry (GOC)", "Aldehydes & Ketones", "Chemical Bonding", "Coordination Compounds", "Electrochemistry", "Chemical Kinetics"),
        "Mathematics": ("Definite Integration", "Differential Equations", "Matrices & Determinants", "Vectors & 3D Geometry", "Conic Sections", "Probability"),
    }
    c1, c2 = st.columns(2)
    subj = c1.selectbox("Subject:", list(chapters.keys()), key="fc_subj")
    chap = c2.selectbox("JEE Chapter:", chapters[subj], key="fc_chap")
    cache_key = f"flashcard_{subj}_{chap}_{selected_language}"
    if st.button("⚡ Load High-Yield Formulas & Trap Alerts", type="primary") and api_key:
        with st.spinner(f"Preparing {chap} sheet in {selected_language}..."):
            client = genai.Client(api_key=api_key)
            prompt = f"Senior Mission JEET Faculty creating a JEE revision card for {subj} - {chap} in {selected_language}: 1. Core Formulas, 2. Exceptions, 3. Top 3 NTA Traps."
            for m in ("gemini-2.5-flash", "gemini-2.0-flash"):
                try:
                    st.session_state[cache_key] = client.models.generate_content(model=m, contents=prompt).text
                    break
                except Exception:
                    continue
    if cache_key in st.session_state:
        st.markdown(st.session_state[cache_key])

def get_vault_questions():
    return (
        {"q": "1. Solid cylinder rolls without slipping down incline θ. Ratio of rotational KE to total KE?", "opts": ("1 : 2", "1 : 3", "2 : 3", "2 : 5"), "ans": 1},
        {"q": "2. If radius of soap bubble is doubled at constant T, excess pressure becomes:", "opts": ("Double", "Half", "Four times", "One-fourth"), "ans": 1},
        {"q": "3. Which intermediate is planar with sp² hybridization?", "opts": ("CH₃⁻", "CH₃⁺", "NH₃", "CCl₃⁻"), "ans": 1},
        {"q": "4. Value of ∫₀^(π/2) [sin³x / (sin³x + cos³x)] dx is:", "opts": ("π / 2", "π / 4", "π / 3", "1"), "ans": 1},
        {"q": "5. Ideal gas undergoes adiabatic expansion. Which quantity decreases?", "opts": ("Entropy", "Internal Energy", "Total Mass", "Molar Heat Capacity"), "ans": 1},
        {"q": "6. For a first-order reaction, time for 75% completion is how many times t₁/₂?", "opts": ("1.5 times", "2 times", "3 times", "4 times"), "ans": 1},
    )

def render_doubt_portal_core(api_key: str, user_key: str, selected_language: str, key_prefix: str = "main"):
    uid = f"{key_prefix}_{int(time.time() * 1000000)}_{id(selected_language)}"

    used_today, is_unlocked = get_doubt_status(user_key)
    remaining = max(0, 10 - used_today)
    if is_unlocked:
        st.success("🔓 **AI Doubt Vault UNLOCKED Today!** Unlimited JEE Doubts Active.")
    else:
        st.info(f"📊 Free Quota: **{used_today} / 10 Used** ({remaining} left today) • **{selected_language}**")

    if used_today >= 10 and not is_unlocked:
        st.warning("🔒 Daily **10 Free AI Doubts** completed! Score **> 15 / 30** in the Vault Test to unlock unlimited doubts today:")
        vault_qs = get_vault_questions()
        ans_map = {i: st.radio(item["q"], item["opts"], index=None, key=f"{uid}_vq_{i}") for i, item in enumerate(vault_qs)}
        if st.button("🚀 Submit Vault Test", type="primary", key=f"{uid}_vsub"):
            score = sum(5 for i, it in enumerate(vault_qs) if ans_map[i] is not None and it["opts"].index(ans_map[i]) == it["ans"])
            if score > 15:
                unlock_doubt_vault_today(user_key)
                st.success(f"🎉 Scored **{score}/30**! Doubt Vault UNLOCKED today!")
                st.rerun()
            else:
                st.error(f"Scored **{score}/30** (Need > 15). Try again tomorrow!")
        return

    doubt_img = st.file_uploader("📷 Snap / Upload Doubt Photo (Max 5 MB):", type=("png", "jpg", "jpeg", "webp"), key=f"{uid}_img_up")
    validated_img = None
    if doubt_img is not None:
        try:
            validated_img = validate_safe_image(doubt_img, max_mb=5)
            st.image(validated_img, width=260)
        except Exception as err:
            st.error(f"🛡️ {err}")

    if "doubt_chat_history" not in st.session_state:
        st.session_state.doubt_chat_history = []
    for msg in st.session_state.doubt_chat_history[-6:]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    with st.form(key=f"{uid}_doubt_form", clear_on_submit=True):
        q_text = st.text_input("Type your Physics, Chemistry, or Math doubt:", placeholder="e.g., Solve this attached image or explain rolling friction...")
        submitted_doubt = st.form_submit_button("⚡ Solve Doubt Now", type="primary", use_container_width=True)

    if submitted_doubt and (q_text.strip() or validated_img is not None):
        if not api_key:
            st.error("API Key not loaded.")
            return
        safe_q = sanitize_text(q_text or "Solve the attached JEE question step by step.", max_len=800)
        disp = f"📷 *[Image Attached]* {safe_q}" if validated_img is not None else safe_q
        st.session_state.doubt_chat_history.append({"role": "user", "content": disp})
        with st.spinner(f"Mission JEET AI solving in {selected_language}..."):
            client = genai.Client(api_key=api_key)
            prompt = f"Senior Mission JEET Faculty solving a JEE doubt in {selected_language}. Structure: 1. **Concept Clarity**, 2. **Step-by-Step Solution**, 3. **JEE Trap Alert**. Question: {safe_q}"

def render_doubt_portal_tab(api_key: str, user_key: str, selected_language: str):
    import streamlit as st
    st.subheader('Mission JEET AI Doubt Portal')
    render_doubt_portal_core(api_key, user_key, selected_language, key_prefix='fulltab')

