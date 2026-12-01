import os
import re
import json
import glob
import time
import textwrap
import streamlit as st
from PIL import Image as PILImage
from pypdf import PdfReader
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
import matplotlib.pyplot as plt
from matplotlib import font_manager

from database import (
    save_test_paper, get_saved_test_names, load_saved_test,
    save_student_result, get_leaderboard, get_growth_analytics,
    get_schedule, add_scheduled_test,
    get_doubt_status, increment_doubt_usage, unlock_doubt_vault_today
)
from manim_engine import (
    generate_manim_video, VOICE_MAP,
    slice_faculty_discussion_video, auto_detect_timestamps_with_ai
)

class JEEQuestion(BaseModel):
    subject: str
    source_tag: str
    difficulty_level: str
    question_text: str
    options: list[str]
    correct_option_index: int
    faculty_concept_note: str
    step_by_step_solution: list[str]
    video_narration_script: list[str]

class JEETestPaper(BaseModel):
    questions: list[JEEQuestion]

def load_permanent_knowledge_base(max_chars=12000):
    pdf_files = glob.glob("knowledge_base/*.pdf")
    combined_text = ""
    for path in pdf_files:
        try:
            reader = PdfReader(path)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    combined_text += f"\n--- Source: {os.path.basename(path)} ---\n" + text
                if len(combined_text) >= max_chars:
                    return combined_text[:max_chars], len(pdf_files)
        except Exception:
            continue
    return combined_text, len(pdf_files)

def get_available_models(client):
    if "cached_models" in st.session_state:
        return st.session_state.cached_models
    preferred = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-pro"]
    discovered = []
    try:
        for m in client.models.list():
            name = m.name.replace("models/", "")
            if "gemini" in name and "embedding" not in name and "imagen" not in name and "veo" not in name:
                discovered.append(name)
    except Exception:
        pass
    ordered = [m for m in preferred if not discovered or m in discovered]
    for d in discovered:
        if d not in ordered and ("flash" in d or "pro" in d):
            ordered.append(d)
    res = ordered if ordered else ["gemini-2.5-flash"]
    st.session_state.cached_models = res
    return res

def generate_strict_jee_test(client, exam_level, num_q, syllabus, kb_text):
    prompt = (
        f"Generate a strictly {exam_level} level test paper with {num_q} questions balanced across Physics, Chemistry, and Mathematics. "
        f"Syllabus Focus: {syllabus}. Match authentic {exam_level} rigor inspired by IE Irodov, Pathfinder, MS Chouhan, and Black Book. "
        "Include `faculty_concept_note` teaching the core concept and warning about traps. "
        f"Reference material: {kb_text if kb_text else 'Standard JEE Target Batch rigor.'}"
    )
    for model_name in get_available_models(client):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=JEETestPaper, temperature=0.6),
            )
            return json.loads(response.text)["questions"]
        except Exception:
            continue
    raise RuntimeError("Gemini models temporarily busy. Try again in 15 seconds.")

def translate_steps_for_sheet(client, steps, language_choice):
    if ("English" in language_choice and "Hinglish" not in language_choice) or not client:
        return steps
    if "ISL" in language_choice:
        return [s.upper() for s in steps]
    prompt = f"Translate these JEE solution steps into {language_choice} keeping equations intact: {json.dumps(steps)}. Return ONLY a JSON list."
    for model_name in get_available_models(client):
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2))
            data = json.loads(resp.text)
            if isinstance(data, list) and len(data) > 0:
                return data
        except Exception:
            continue
    return steps

def render_handwritten_sheet(steps, q_num, language_choice="English (Indian)", api_key=""):
    os.makedirs("handwritten_sheets", exist_ok=True)
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", language_choice)[:10]
    out_path = f"handwritten_sheets/sol_q{q_num}_{lang_slug}.png"
    if os.path.exists(out_path):
        return out_path
    display_steps = steps
    if ("English" not in language_choice or "Hinglish" in language_choice) and api_key:
        try:
            display_steps = translate_steps_for_sheet(genai.Client(api_key=api_key), steps, language_choice)
        except Exception:
            pass
    fig, ax = plt.subplots(figsize=(10, 7), dpi=150)
    fig.patch.set_facecolor("#FDFBF7")
    ax.set_facecolor("#FDFBF7")
    for y in range(1, 15):
        ax.axhline(y / 15, color="#D6E4F0", linewidth=0.7)
    ax.axvline(0.08, color="#F4A4A4", linewidth=1.2)
    nirmala = "C:/Windows/Fonts/Nirmala.ttf" if os.path.exists("C:/Windows/Fonts/Nirmala.ttf") else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
    prop = font_manager.FontProperties(fname=nirmala, size=13) if os.path.exists(nirmala) else font_manager.FontProperties(family="sans-serif", size=12)
    full_text = f"PRAHAR TEST SERIES - Mission JEET Solution Sheet (Q{q_num} | {language_choice})\n\n"
    for idx, s in enumerate(display_steps, 1):
        full_text += textwrap.fill(f"Step {idx}: {s}", width=68) + "\n\n"
    ax.text(0.10, 0.92, full_text, transform=ax.transAxes, fontproperties=prop, color="#1A237E", verticalalignment="top")
    ax.axis("off")
    plt.tight_layout(pad=0)
    plt.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_path

def render_video_section(q, idx, api_key, test_slug, language_choice="English (Indian)"):
    os.makedirs("pre_rendered_videos", exist_ok=True)
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", language_choice)[:10]
    cached_path = f"pre_rendered_videos/{test_slug}_q{idx+1}_{lang_slug}.mp4"
    if os.path.exists(cached_path):
        st.video(cached_path)
        return
    if not api_key:
        st.error("Enter Gemini API key in sidebar.")
        return
    with st.spinner(f"Preparing Concept + Solution video ({language_choice})..."):
        vid_path = generate_manim_video(genai.Client(api_key=api_key), q, idx + 1, language_choice)
        if vid_path and os.path.exists(vid_path):
            os.replace(vid_path, cached_path)
            st.video(cached_path)

def get_vault_challenge_questions():
    return (
        {"q": "1. Solid cylinder rolls without slipping down incline θ. Ratio of rotational KE to total KE?", "opts": ("1 : 2", "1 : 3", "2 : 3", "2 : 5"), "ans": 1},
        {"q": "2. If radius of soap bubble is doubled at constant T, excess pressure becomes:", "opts": ("Double", "Half", "Four times", "One-fourth"), "ans": 1},
        {"q": "3. Which intermediate is planar with sp² hybridization?", "opts": ("CH₃⁻", "CH₃⁺", "NH₃", "CCl₃⁻"), "ans": 1},
        {"q": "4. Value of ∫₀^(π/2) [sin³x / (sin³x + cos³x)] dx is:", "opts": ("π / 2", "π / 4", "π / 3", "1"), "ans": 1},
        {"q": "5. Ideal gas undergoes adiabatic expansion. Which quantity decreases?", "opts": ("Entropy", "Internal Energy", "Total Mass", "Molar Heat Capacity"), "ans": 1},
        {"q": "6. For a first-order reaction, time for 75% completion is how many times t₁/₂?", "opts": ("1.5 times", "2 times", "3 times", "4 times"), "ans": 1},
    )

def render_doubt_portal_tab(api_key, user_key, selected_language):
    st.subheader("🤖 Mission JEET AI Doubt Portal (100% Free — No Signup Required)")
    used_today, is_unlocked = get_doubt_status(user_key)
    remaining = max(0, 10 - used_today)
    c1, c2 = st.columns(2)
    if is_unlocked:
        c1.success("🔓 **AI Doubt Vault UNLOCKED Today!** Unlimited JEE Doubt Solutions Active.")
    else:
        c1.info(f"📊 Daily Free Doubt Quota: **{used_today} / 10 Used** ({remaining} remaining today)")
    c2.caption(f"Language: **{selected_language}** • Resets automatically every 24 hours")

    if used_today >= 10 and not is_unlocked:
        st.warning("🔒 You have completed your **10 Free AI Doubt Solutions** for today!")
        st.markdown("### 🏆 Challenge: **Unlock Your AI Doubt Vault** (30 Marks Test)")
        st.write("Score **more than 15 marks out of 30** (6 questions × 5 marks each) to immediately unlock unlimited doubts today!")
        vault_qs = get_vault_challenge_questions()
        ans_map = {i: st.radio(item["q"], item["opts"], index=None, key=f"vq_{i}") for i, item in enumerate(vault_qs)}
        if st.button("🚀 Submit 'Unlock Your AI Doubt Vault' Test", type="primary"):
            score = sum(5 for i, it in enumerate(vault_qs) if ans_map[i] is not None and it["opts"].index(ans_map[i]) == it["ans"])
            if score > 15:
                unlock_doubt_vault_today(user_key)
                st.success(f"🎉 Scored **{score} / 30**! Your **AI Doubt Vault** is now UNLOCKED today!")
                st.rerun()
            else:
                st.error(f"Scored **{score} / 30** (Need > 15 marks). Try again or return tomorrow for 10 fresh doubts!")
        return

    st.markdown("#### 📷 Snap or Upload a Photo of Your Doubt")
    doubt_img_file = st.file_uploader("Upload image of your Physics, Chemistry, or Math question:", type=("png", "jpg", "jpeg", "webp"), key="doubt_img_uploader")
    if doubt_img_file is not None:
        st.image(doubt_img_file, caption="Attached Doubt Image", width=340)

    if "doubt_chat_history" not in st.session_state:
        st.session_state.doubt_chat_history = []
    for msg in st.session_state.doubt_chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    doubt_prompt = st.chat_input("Type your JEE doubt here (or type 'Solve this image' after uploading a photo)...")
    if doubt_prompt:
        if not api_key:
            st.error("Enter Gemini API Key in the left sidebar.")
            return
        user_display = f"📷 *[Attached Doubt Image]*\n\n{doubt_prompt}" if doubt_img_file else doubt_prompt
        st.session_state.doubt_chat_history.append({"role": "user", "content": user_display})
        with st.chat_message("user"):
            st.markdown(user_display)
        with st.chat_message("assistant"):
            with st.spinner(f"Solving your doubt in {selected_language}..."):
                client = genai.Client(api_key=api_key)
                prompt = f"You are a senior Mission JEET Faculty solving a JEE doubt in {selected_language}. Structure: 1. **Concept Clarity**, 2. **Step-by-Step Solution**, 3. **JEE Trap Alert**. Question: {doubt_prompt}"
                payload = [prompt, PILImage.open(doubt_img_file)] if doubt_img_file is not None else [prompt]
                reply = "Please try again."
                for m in get_available_models(client):
                    try:
                        reply = client.models.generate_content(model=m, contents=payload).text
                        break
                    except Exception:
                        continue
                st.markdown(reply)
                st.session_state.doubt_chat_history.append({"role": "assistant", "content": reply})
                increment_doubt_usage(user_key)
                st.rerun()

def render_planner_tab():
    st.subheader("📅 PRAHAR TEST SERIES Official Test Calendar")
    st.dataframe(get_schedule(), use_container_width=True, hide_index=True)

def render_rank_tab():
    st.subheader("🏆 PRAHAR TEST SERIES All-India Rank Leaderboard")
    df = get_leaderboard()
    if df.empty:
        st.info("No test submissions yet. Attempt a free test to claim AIR #1!")
        return
    st.dataframe(df, use_container_width=True)

def render_admin_tab(api_key, admin_secret):
    if st.text_input("Enter Faculty Admin Password:", type="password") != admin_secret:
        st.warning("Enter Faculty Password (**prahar2026**) to unlock Studio.")
        return
    st.success("Mission JEET Faculty Studio Unlocked")
    kb_text, kb_count = load_permanent_knowledge_base()
    st.info(f"Knowledge Base Active: **{kb_count} PDF(s)** loaded from `C:\\vectraq\\knowledge_base`.")

    st.subheader("0. Upload Mission JEET Modules & Past Papers (.pdf)")
    uploaded_pdfs = st.file_uploader("Upload Mission JEET PDFs anytime to enrich AI question generation:", type=("pdf",), accept_multiple_files=True, key="kb_pdf_up")
    if uploaded_pdfs:
        os.makedirs("knowledge_base", exist_ok=True)
        for pdf in uploaded_pdfs:
            with open(os.path.join("knowledge_base", pdf.name), "wb") as f:
                f.write(pdf.getbuffer())
        st.success(f"✅ Saved {len(uploaded_pdfs)} PDF(s) to Knowledge Base! Click Rerun or generate your test below.")

    st.subheader("1. Build & Save New JEE Test Paper")
    c1, c2 = st.columns(2)
    new_title = c1.text_input("Unique Test Name", placeholder="PRAHAR 2027 All-India Open Mock - 01")
    exam_lvl = c1.selectbox("Exam Standard", ("JEE Advanced", "JEE Main"))
    num_q = c2.slider("Number of Questions", 3, 30, 6)
    syllabus = c2.text_input("Test Syllabus", value="Rotational Motion, Electrostatics, Organic Mechanisms, Calculus")
    if st.button("🚀 Generate & Publish Free Test Paper", type="primary"):
        if api_key and new_title:
            with st.spinner("Synthesizing JEE paper..."):
                q_list = generate_strict_jee_test(genai.Client(api_key=api_key), exam_lvl, num_q, syllabus, kb_text)
                save_test_paper(new_title, exam_lvl, syllabus, q_list)
                st.success(f"✅ Published '{new_title}'!")

    st.divider()
    st.subheader("1A. Pre-Render All AI Videos (0-Second Load for Students)")
    saved_tests = get_saved_test_names()
    if saved_tests:
        pre_test = st.selectbox("Select Test:", saved_tests, key="pre_vid_test")
        pre_lang = st.selectbox("Language / ISL Mode:", list(VOICE_MAP.keys()), key="pre_vid_lang")
        if st.button("⚡ Pre-Render All Videos for This Test"):
            if api_key:
                _, q_items = load_saved_test(pre_test)
                t_slug = "".join(c if c.isalnum() else "_" for c in pre_test)
                l_slug = re.sub(r"[^a-zA-Z0-9]", "", pre_lang)[:10]
                os.makedirs("pre_rendered_videos", exist_ok=True)
                client = genai.Client(api_key=api_key)
                prog = st.progress(0)
                for idx, q_item in enumerate(q_items):
                    out_vid = f"pre_rendered_videos/{t_slug}_q{idx+1}_{l_slug}.mp4"
                    if not os.path.exists(out_vid):
                        vp = generate_manim_video(client, q_item, idx + 1, pre_lang)
                        if vp and os.path.exists(vp):
                            os.replace(vp, out_vid)
                    prog.progress((idx + 1) / len(q_items))
                st.success("✅ All AI Videos pre-rendered!")

    st.divider()
    st.subheader("1B. Import Full-Length 'By MJ Tutor' Video (AI Question Splitter)")
    if saved_tests:
        target_test = st.selectbox("Select Test for Video:", saved_tests, key="vid_split_test")
        full_vid = st.file_uploader("Upload Full-Length Faculty Video (.mp4)", type=("mp4", "mov", "mkv"))
        ts_input = st.text_input("Timestamps in Seconds (Q_num: start-end)", placeholder="1: 0-145, 2: 146-310")
        if st.button("✂️ Split & Attach Faculty Videos"):
            if full_vid and ts_input:
                os.makedirs("manim_temp", exist_ok=True)
                tmp_p = os.path.join("manim_temp", f"full_{full_vid.name}")
                with open(tmp_p, "wb") as f:
                    f.write(full_vid.getbuffer())
                t_slug = "".join(c if c.isalnum() else "_" for c in target_test)
                ts_map = {}
                for part in ts_input.split(","):
                    if ":" in part and "-" in part:
                        qs, sp = part.split(":")
                        s1, s2 = sp.split("-")
                        ts_map[int(qs.strip())] = (float(s1.strip()), float(s2.strip()))
                cnt = slice_faculty_discussion_video(tmp_p, t_slug, ts_map)
                st.success(f"✅ Split into {cnt} question videos!")

    st.divider()
    st.subheader("2. Add Date to 2027 Student Test Planner")
    p_date = st.date_input("Test Date")
    p_name = st.text_input("Test Title", placeholder="PRAHAR 2027 All-India Open Mock - 01")
    p_lvl = st.selectbox("Level", ("JEE Main", "JEE Advanced"), key="plan_lvl")
    p_syl = st.text_input("Syllabus", key="plan_syl")
    p_ref = st.text_input("Sources & Access", value="Free Open Test • No Signup Required")
    if st.button("Add to Calendar") and p_name:
        add_scheduled_test(str(p_date), p_name, p_lvl, p_syl, p_ref)
        st.success("✅ Added to Calendar!")

