import os
import re
import html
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
from manim_engine import generate_manim_video, VOICE_MAP


def slice_faculty_discussion_video(full_video_path: str, test_slug: str, timestamp_map: dict, folder_root: str = "faculty_videos") -> int:
    try:
        from moviepy import VideoFileClip
    except ImportError:
        from moviepy.editor import VideoFileClip
    out_dir = os.path.join(folder_root, test_slug)
    os.makedirs(out_dir, exist_ok=True)
    full_clip = VideoFileClip(full_video_path)
    max_dur = full_clip.duration
    saved_count = 0
    for q_num, (start_s, end_s) in timestamp_map.items():
        s_clamped = max(0.0, min(float(start_s), max_dur - 1.0))
        e_clamped = max(s_clamped + 1.0, min(float(end_s), max_dur))
        sub = full_clip.subclipped(s_clamped, e_clamped) if hasattr(full_clip, "subclipped") else full_clip.subclip(s_clamped, e_clamped)
        out_file = os.path.join(out_dir, f"q{q_num}.mp4")
        sub.write_videofile(out_file, codec="libx264", audio_codec="aac", preset="ultrafast", logger=None)
        sub.close()
        saved_count += 1
    full_clip.close()
    return saved_count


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
        raise ValueError(f"Security Block: '{uploaded_pdf.name}' is not a genuine PDF file.")
    return data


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
        vid_path = generate_manim_video(genai.Client(api_key=api_key), q, idx + 1, language_choice, test_slug=test_slug)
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
