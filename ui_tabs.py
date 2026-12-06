import os
import io
import re
import html
import json
import glob
import time
import textwrap
from datetime import datetime
import streamlit as st
from PIL import Image as PILImage, ImageDraw
from pypdf import PdfReader
from pydantic import BaseModel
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
from manim_engine import generate_manim_video, VOICE_MAP


def sanitize_text(raw: str, max_len: int = 120) -> str:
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


def validate_safe_pdf(uploaded_pdf, max_mb: int = 15) -> bytes:
    if uploaded_pdf.size > max_mb * 1024 * 1024:
        raise ValueError(f"PDF '{uploaded_pdf.name}' exceeds {max_mb} MB limit.")
    data = uploaded_pdf.getvalue()
    if not data.startswith(b"%PDF-"):
        raise ValueError(f"Security Block: '{uploaded_pdf.name}' is not a genuine PDF.")
    return data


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
        x1 = x0 + 152
        draw.rectangle((x0, 248, x1, 372), fill=(20, 29, 54), outline=col, width=2)
        draw.text((x0 + 14, 268), label, fill=(203, 213, 225))
        draw.text((x0 + 14, 312), val, fill=col)

    draw.line((44, 412, 856, 412), fill=(212, 175, 55), width=1)
    draw.text((48, 434), "Verified Digital Scorecard  •  100% Free Inclusive JEE Portal (prahar-test-series)", fill=(148, 163, 184))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_weak_topic_diagnostic(questions: list, user_answers: dict, api_key: str, selected_language: str):
    st.subheader("🧠 Smart Weak-Topic Diagnostic & 7-Day Mission JEET Revision Plan")
    weak_items = []
    for idx, q in enumerate(questions):
        u_ans = user_answers.get(idx, -1)
        if u_ans != q["correct_option_index"]:
            status = "Unattempted" if u_ans == -1 else "Incorrect (-1)"
            weak_items.append(f"Q{idx+1} [{q['subject']} | {q['source_tag']} — {status}]: {q['question_text'][:120]}")

    if not weak_items:
        st.success("🏆 **100% Accuracy!** You solved every single question correctly. Focus on maintaining speed under timed JEE Advanced pressure!")
        return

    st.warning(f"📌 Found **{len(weak_items)} question(s)** that were either incorrect or unattempted:")
    for item in weak_items[:6]:
        st.markdown(f"- {item}")

    diag_key = f"diag_plan_{len(weak_items)}_{selected_language}"
    if diag_key in st.session_state:
        st.markdown(st.session_state[diag_key])
        return

    if st.button("✨ Generate Personalized 7-Day Revision Plan", key="btn_gen_weak_plan"):
        if not api_key:
            st.error("API Key not loaded.")
            return
        with st.spinner("Mission JEET AI building your 7-day weak-topic recovery roadmap..."):
            client = genai.Client(api_key=api_key)
            prompt = (
                f"You are a senior Mission JEET Faculty mentoring a JEE student in {selected_language}. "
                f"Based on these missed/unattempted test questions:\n" + "\n".join(weak_items[:8]) +
                "\nIdentify the Top 3 Weak Concepts/Traps and write a crisp, actionable **7-Day Mission JEET Revision Plan** with daily practice targets."
            )
            for m in get_available_models(client):
                try:
                    resp = client.models.generate_content(model=m, contents=prompt)
                    st.session_state[diag_key] = resp.text
                    st.markdown(resp.text)
                    break
                except Exception:
                    continue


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
    combined = ""
    for path in pdf_files:
        try:
            reader = PdfReader(path)
            for page in reader.pages:
                txt = page.extract_text()
                if txt:
                    combined += f"\n--- Source: {os.path.basename(path)} ---\n" + txt
                if len(combined) >= max_chars:
                    return combined[:max_chars], len(pdf_files)
        except Exception:
            continue
    return combined, len(pdf_files)


def get_available_models(client):
    if "cached_models" in st.session_state:
        return st.session_state.cached_models
    res = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-pro"]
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
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=JEETestPaper, temperature=0.6),
            )
            return json.loads(resp.text)["questions"]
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
