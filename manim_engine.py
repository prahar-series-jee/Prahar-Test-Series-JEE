import os
import re
import json
import time
import math
import asyncio
import textwrap
import subprocess
import edge_tts
from PIL import Image, ImageDraw
from google.genai import types

try:
    from moviepy import VideoFileClip, AudioFileClip
except ImportError:
    from moviepy.editor import VideoFileClip, AudioFileClip

VOICE_MAP = {
    "English (Indian)": "en-IN-PrabhatNeural",
    "Hindi (हिन्दी)": "hi-IN-MadhurNeural",
    "Hinglish (Hindi + English)": "hi-IN-MadhurNeural",
    "Bengali (বাংলা)": "bn-IN-BashkarNeural",
    "Tamil (தமிழ்)": "ta-IN-ValluvarNeural",
    "Telugu (తెలుగు)": "te-IN-MohanNeural",
    "Marathi (मराठी)": "mr-IN-ManoharNeural",
    "Indian Sign Language (ISL) — Deaf Accessibility": "en-IN-PrabhatNeural",
}

ISL_HANDSHAPES = {
    "A": (1, 0, 0, 0, 0, True, -12), "B": (0, 1, 1, 1, 1, False, -20), "C": (1, 1, 1, 1, 1, False, -10),
    "D": (0, 1, 0, 0, 0, True, -22), "E": (0, 0, 0, 0, 0, True, -8), "F": (1, 0, 1, 1, 1, True, -16),
    "G": (1, 1, 0, 0, 0, False, -6), "H": (0, 1, 1, 0, 0, True, -14), "I": (0, 0, 0, 0, 1, True, -18),
    "J": (0, 0, 0, 0, 1, False, -4), "K": (1, 1, 1, 0, 0, True, -20), "L": (1, 1, 0, 0, 0, False, -18),
    "M": (0, 1, 1, 1, 0, True, -10), "N": (0, 1, 1, 0, 0, True, -10), "O": (1, 1, 1, 1, 1, True, -15),
    "P": (1, 1, 0, 0, 0, True, -5), "Q": (1, 1, 0, 0, 0, True, -5), "R": (0, 1, 1, 0, 0, True, -18),
    "S": (0, 0, 0, 0, 0, True, -12), "T": (1, 0, 0, 0, 0, True, -14), "U": (0, 1, 1, 0, 0, False, -22),
    "V": (0, 1, 1, 0, 0, False, -22), "W": (0, 1, 1, 1, 0, False, -22), "X": (0, 1, 0, 0, 0, True, -12),
    "Y": (1, 0, 0, 0, 1, False, -16), "Z": (0, 1, 0, 0, 0, False, -8), "0": (1, 1, 1, 1, 1, True, -15),
    "1": (0, 1, 0, 0, 0, False, -22), "2": (0, 1, 1, 0, 0, False, -22), "3": (1, 1, 1, 0, 0, False, -22),
    "4": (0, 1, 1, 1, 1, False, -22), "5": (1, 1, 1, 1, 1, False, -22),
}

_CACHED_FACULTY_IMG = None
_CACHED_ISL_WOMAN_IMG = None


def cleanup_old_temp_files(max_age_sec: int = 1800):
    if not os.path.exists("manim_temp"):
        return
    now = time.time()
    for fname in os.listdir("manim_temp"):
        fpath = os.path.join("manim_temp", fname)
        try:
            if os.path.isfile(fpath) and (now - os.path.getmtime(fpath)) > max_age_sec:
                os.remove(fpath)
        except Exception:
            pass


def get_faculty_sprite():
    global _CACHED_FACULTY_IMG
    if not os.path.exists("faculty_standing.png"):
        return None
    if _CACHED_FACULTY_IMG is None:
        _CACHED_FACULTY_IMG = Image.open("faculty_standing.png").convert("RGBA")
    img_copy = _CACHED_FACULTY_IMG.copy()
    img_copy.thumbnail((210, 310))
    return img_copy


def get_isl_woman_sprite():
    global _CACHED_ISL_WOMAN_IMG
    if not os.path.exists("isl_woman.png"):
        return None
    if _CACHED_ISL_WOMAN_IMG is None:
        _CACHED_ISL_WOMAN_IMG = Image.open("isl_woman.png").convert("RGBA")
    img_copy = _CACHED_ISL_WOMAN_IMG.copy()
    img_copy.thumbnail((215, 290))
    return img_copy


def get_available_models(client):
    preferred = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-pro"]
    discovered = []
    try:
        for m in client.models.list():
            name = m.name.replace("models/", "")
            if "gemini" in name and "flash" in name and "embedding" not in name:
                discovered.append(name)
    except Exception:
        pass
    ordered = [m for m in preferred if not discovered or m in discovered]
    for d in discovered:
        if d not in ordered:
            ordered.append(d)
    return ordered if ordered else ["gemini-2.5-flash"]


def generate_localized_teaching_plan(client, question_data: dict, language_choice: str) -> dict:
    if language_choice == "English (Indian)" and question_data.get("faculty_concept_note"):
        return {
            "concept_title": f"{question_data.get('subject', 'JEE')} Core Concept",
            "concept_teaching": question_data["faculty_concept_note"],
            "solution_steps": question_data.get("step_by_step_solution", [])
        }
    is_isl = "ISL" in language_choice
    prompt = (
        f"You are a senior Mission JEET Faculty teaching a JEE aspirant in {language_choice}. "
        f"Question: {question_data['question_text'][:300]}. "
        f"Steps: {question_data['step_by_step_solution']}. "
        "Return compact JSON with 3 keys: 'concept_title' (short English title), "
        f"'concept_teaching' (2 concise sentences teaching the concept first in {language_choice}), "
        f"'solution_steps' (list of concise step explanations in {language_choice}). "
        + ("Use clear Indian Sign Language (ISL) visual gloss order with uppercase STEM sign words. " if is_isl else "")
        + "Output ONLY valid JSON."
    )
    for model_name in get_available_models(client):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
            )
            return json.loads(response.text)
        except Exception:
            continue
    return {
        "concept_title": f"Core {question_data.get('subject', 'JEE')} Concept",
        "concept_teaching": question_data.get("faculty_concept_note", "Apply core physical laws and boundary conditions."),
        "solution_steps": question_data.get("step_by_step_solution", ["Apply formula and solve."])
    }


def create_voiceover_audio(script_text: str, file_tag: str, language_choice: str, q_num: int = 1) -> str:
    os.makedirs("manim_temp", exist_ok=True)
    os.makedirs("faculty_voices", exist_ok=True)
    for ext in ("mp3", "wav", "m4a"):
        custom_voice = os.path.join("faculty_voices", f"q{q_num}.{ext}")
        if os.path.exists(custom_voice) and os.path.getsize(custom_voice) > 500:
            return os.path.abspath(custom_voice)
    mp3_path = os.path.abspath(f"manim_temp/audio_{file_tag}.mp3")
    voice_id = VOICE_MAP.get(language_choice, "en-IN-PrabhatNeural")

    async def _tts():
        communicate = edge_tts.Communicate(script_text[:500], voice_id, rate="+10%", pitch="-2Hz")
        await communicate.save(mp3_path)

    asyncio.run(_tts())
    return mp3_path


def draw_articulated_hand(draw: ImageDraw.Draw, cx: int, cy: int, char: str, mirror: bool = False):
    profile = ISL_HANDSHAPES.get(char.upper(), (1, 1, 1, 1, 1, False, -10))
    thumb_ext, idx_ext, mid_ext, ring_ext, pinky_ext, two_hand, _ = profile
    skin = (238, 186, 134)
    outline = (135, 82, 38)
    draw.rounded_rectangle((cx - 13, cy - 9, cx + 13, cy + 14), radius=5, fill=skin, outline=outline, width=2)
    finger_specs = [(-10, idx_ext, 19), (-3, mid_ext, 23), (4, ring_ext, 20), (10, pinky_ext, 16)]
    if mirror:
        finger_specs = [(-fx, ext, length) for fx, ext, length in finger_specs]
    for fx, is_open, full_len in finger_specs:
        if is_open:
            draw.rounded_rectangle((cx + fx - 3, cy - 9 - full_len, cx + fx + 3, cy - 7), radius=2, fill=skin, outline=outline, width=1)
        else:
            draw.ellipse((cx + fx - 3, cy - 11, cx + fx + 3, cy - 3), fill=skin, outline=outline, width=1)
    t_dir = 1 if mirror else -1
    if thumb_ext:
        draw.line((cx + t_dir * 12, cy + 4, cx + t_dir * 23, cy - 6), fill=skin, width=5)
    else:
        draw.line((cx + t_dir * 11, cy + 3, cx + t_dir * 3, cy + 1), fill=skin, width=5)
    return two_hand


def draw_woman_isl_interpreter(img: Image.Image, draw: ImageDraw.Draw, frame_idx: int, active_word: str):
    draw.rectangle((602, 58, 838, 425), fill=(15, 23, 42), outline=(74, 222, 128), width=2)
    draw.text((614, 65), "ISL WOMAN INTERPRETER", fill=(74, 222, 128))

    clean_word = re.sub(r"[^A-Za-z0-9]", "", active_word).upper() or "CONCEPT"
    active_char = clean_word[(frame_idx // 2) % len(clean_word)]
    profile = ISL_HANDSHAPES.get(active_char, (1, 1, 1, 1, 1, True, -12))
    _, _, _, _, _, two_hand, arm_y_shift = profile

    t = frame_idx * 0.55
    wave_x = int(16 * math.sin(t))
    wave_y = int(11 * math.cos(t)) + arm_y_shift
    cx = 720

    woman_sprite = get_isl_woman_sprite()
    if woman_sprite is not None:
        wx = 612 + (215 - woman_sprite.width) // 2
        wy = 352 - woman_sprite.height
        img.paste(woman_sprite, (wx, wy), woman_sprite)
    else:
        draw.ellipse((cx - 32, 92, cx + 32, 178), fill=(24, 20, 20))
        draw.ellipse((cx - 16, 82, cx + 16, 106), fill=(24, 20, 20))
        draw.polygon([(cx - 46, 174), (cx + 46, 174), (cx + 52, 348), (cx - 52, 348)], fill=(17, 24, 39), outline=(74, 222, 128))
        draw.line([(cx - 34, 176), (cx + 28, 345)], fill=(55, 65, 81), width=8)
        draw.rectangle((cx - 9, 154, cx + 9, 178), fill=(238, 186, 134))
        draw.ellipse((cx - 24, 98, cx + 24, 158), fill=(238, 186, 134), outline=(180, 125, 75), width=2)
        draw.pieslice((cx - 26, 94, cx + 26, 128), start=180, end=360, fill=(24, 20, 20))
        draw.ellipse((cx - 2, 113, cx + 2, 117), fill=(220, 38, 38))
        brow_y = 117 if (frame_idx // 2) % 2 == 0 else 114
        draw.line((cx - 15, brow_y, cx - 5, brow_y - 1), fill=(24, 20, 20), width=2)
        draw.line((cx + 5, brow_y - 1, cx + 15, brow_y), fill=(24, 20, 20), width=2)
        draw.ellipse((cx - 12, 122, cx - 7, 127), fill=(15, 23, 42))
        draw.ellipse((cx + 7, 122, cx + 12, 127), fill=(15, 23, 42))
        draw.arc((cx - 8, 136, cx + 8, 148), start=15, end=165, fill=(165, 42, 42), width=2)

    lx = cx - 24 + wave_x
    ly = 238 + wave_y
    rx = cx + 24 - wave_x
    ry = 238 + (wave_y if two_hand else -wave_y // 2)
    draw.line([(cx - 44, 184), (cx - 64, 240 + wave_y // 2), (lx, ly)], fill=(17, 24, 39), width=12)
    draw.line([(cx + 44, 184), (cx + 64, 240 - wave_y // 2), (rx, ry)], fill=(17, 24, 39), width=12)

    draw_articulated_hand(draw, lx, ly, active_char, mirror=False)
