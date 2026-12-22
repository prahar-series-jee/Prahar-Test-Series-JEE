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

ISL_SHAPES = {
    "A": (1, 0, 0, 0, 0, True, -12), "B": (0, 1, 1, 1, 1, False, -20), "C": (1, 1, 1, 1, 1, False, -10),
    "D": (0, 1, 0, 0, 0, True, -22), "E": (0, 0, 0, 0, 0, True, -8), "F": (1, 0, 1, 1, 1, True, -16),
    "G": (1, 1, 0, 0, 0, False, -6), "H": (0, 1, 1, 0, 0, True, -14), "I": (0, 0, 0, 0, 1, True, -18),
    "K": (1, 1, 1, 0, 0, True, -20), "L": (1, 1, 0, 0, 0, False, -18), "M": (0, 1, 1, 1, 0, True, -10),
    "N": (0, 1, 1, 0, 0, True, -10), "O": (1, 1, 1, 1, 1, True, -15), "R": (0, 1, 1, 0, 0, True, -18),
    "S": (0, 0, 0, 0, 0, True, -12), "U": (0, 1, 1, 0, 0, False, -22), "V": (0, 1, 1, 0, 0, False, -22),
    "W": (0, 1, 1, 1, 0, False, -22), "Y": (1, 0, 0, 0, 1, False, -16), "1": (0, 1, 0, 0, 0, False, -22),
    "2": (0, 1, 1, 0, 0, False, -22), "3": (1, 1, 1, 0, 0, False, -22), "5": (1, 1, 1, 1, 1, False, -22),
}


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
        f"Question: {question_data['question_text'][:300]}. Steps: {question_data['step_by_step_solution']}. "
        "Return compact JSON with keys: 'concept_title', 'concept_teaching', 'solution_steps'. "
        + ("Use clear ISL gloss with uppercase STEM sign words. " if is_isl else "")
        + "Output ONLY valid JSON."
    )
    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
            )
            return json.loads(resp.text)
        except Exception:
            continue
    return {
        "concept_title": f"Core {question_data.get('subject', 'JEE')} Concept",
        "concept_teaching": question_data.get("faculty_concept_note", "Apply core physical laws and boundary conditions."),
        "solution_steps": question_data.get("step_by_step_solution", ["Apply formula and solve."])
    }


def create_voiceover_audio(script_text: str, file_tag: str, language_choice: str, q_num: int = 1) -> str:
    os.makedirs("manim_temp", exist_ok=True)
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


def get_audio_duration_sec(audio_path: str, fallback_words: int = 45) -> float:
    try:
        from moviepy import AudioFileClip
        aud = AudioFileClip(audio_path)
        dur = float(aud.duration)
        aud.close()
        return max(4.0, round(dur, 2))
    except Exception:
        try:
            from moviepy.editor import AudioFileClip
            aud = AudioFileClip(audio_path)
            dur = float(aud.duration)
            aud.close()
            return max(4.0, round(dur, 2))
        except Exception:
            return max(6.0, round(fallback_words / 2.3, 2))


def draw_hand(draw: ImageDraw.Draw, cx: int, cy: int, char: str, mirror: bool = False):
    t_ext, i_ext, m_ext, r_ext, p_ext, two_hand, _ = ISL_SHAPES.get(char.upper(), (1, 1, 1, 1, 1, True, -12))
    skin, outline = (238, 186, 134), (135, 82, 38)
    draw.rounded_rectangle((cx - 13, cy - 9, cx + 13, cy + 14), radius=5, fill=skin, outline=outline, width=2)
    specs = [(-10, i_ext, 19), (-3, m_ext, 23), (4, r_ext, 20), (10, p_ext, 16)]
    if mirror:
        specs = [(-fx, ext, ln) for fx, ext, ln in specs]
    for fx, is_open, ln in specs:
        if is_open:
            draw.rounded_rectangle((cx + fx - 3, cy - 9 - ln, cx + fx + 3, cy - 7), radius=2, fill=skin, outline=outline, width=1)
        else:
            draw.ellipse((cx + fx - 3, cy - 11, cx + fx + 3, cy - 3), fill=skin, outline=outline, width=1)
    td = 1 if mirror else -1
    if t_ext:
        draw.line((cx + td * 12, cy + 4, cx + td * 23, cy - 6), fill=skin, width=5)
    return two_hand


def draw_woman_isl(img: Image.Image, draw: ImageDraw.Draw, frame_idx: int, active_word: str):
    draw.rectangle((602, 58, 838, 425), fill=(15, 23, 42), outline=(74, 222, 128), width=2)
    draw.text((614, 65), "ISL WOMAN INTERPRETER", fill=(74, 222, 128))
    clean_w = re.sub(r"[^A-Za-z0-9]", "", active_word).upper() or "CONCEPT"
    ch = clean_w[(frame_idx // 2) % len(clean_w)]
    _, _, _, _, _, two_hand, y_shift = ISL_SHAPES.get(ch, (1, 1, 1, 1, 1, True, -12))
    t = frame_idx * 0.55
    wx, wy, cx = int(16 * math.sin(t)), int(11 * math.cos(t)) + y_shift, 720
    if os.path.exists("isl_woman.png"):
        sp = Image.open("isl_woman.png").convert("RGBA")
        sp.thumbnail((215, 290))
        img.paste(sp, (612 + (215 - sp.width) // 2, 352 - sp.height), sp)
    else:
        draw.ellipse((cx - 32, 92, cx + 32, 178), fill=(24, 20, 20))
        draw.ellipse((cx - 16, 82, cx + 16, 106), fill=(24, 20, 20))
        draw.polygon([(cx - 46, 174), (cx + 46, 174), (cx + 52, 348), (cx - 52, 348)], fill=(17, 24, 39), outline=(74, 222, 128))
        draw.line([(cx - 34, 176), (cx + 28, 345)], fill=(55, 65, 81), width=8)
        draw.rectangle((cx - 9, 154, cx + 9, 178), fill=(238, 186, 134))
        draw.ellipse((cx - 24, 98, cx + 24, 158), fill=(238, 186, 134), outline=(180, 125, 75), width=2)
        draw.pieslice((cx - 26, 94, cx + 26, 128), start=180, end=360, fill=(24, 20, 20))
        draw.ellipse((cx - 2, 113, cx + 2, 117), fill=(220, 38, 38))
        by = 117 if (frame_idx // 2) % 2 == 0 else 114
        draw.line((cx - 15, by, cx - 5, by - 1), fill=(24, 20, 20), width=2)
        draw.line((cx + 5, by - 1, cx + 15, by), fill=(24, 20, 20), width=2)
        draw.ellipse((cx - 12, 122, cx - 7, 127), fill=(15, 23, 42))
        draw.ellipse((cx + 7, 122, cx + 12, 127), fill=(15, 23, 42))
        draw.arc((cx - 8, 136, cx + 8, 148), start=15, end=165, fill=(165, 42, 42), width=2)
    lx, ly = cx - 24 + wx, 238 + wy
    rx, ry = cx + 24 - wx, 238 + (wy if two_hand else -wy // 2)
    draw.line([(cx - 44, 184), (cx - 64, 240 + wy // 2), (lx, ly)], fill=(17, 24, 39), width=12)
    draw.line([(cx + 44, 184), (cx + 64, 240 - wy // 2), (rx, ry)], fill=(17, 24, 39), width=12)
    draw_hand(draw, lx, ly, ch, mirror=False)
    draw_hand(draw, rx, ry, ch if two_hand else "B", mirror=True)
    draw.rectangle((610, 354, 830, 418), fill=(11, 19, 43), outline=(212, 175, 55), width=1)
    draw.text((618, 362), f"SIGNING: {clean_w[:12]}", fill=(74, 222, 128))
    draw.text((618, 386), f"ISL Handshape: [{ch}]", fill=(212, 175, 55))


def draw_faculty_panel(img: Image.Image, draw: ImageDraw.Draw, frame_idx: int, is_isl: bool, active_word: str):
    if is_isl:
        draw_woman_isl(img, draw, frame_idx, active_word)
        return
    draw.rectangle((602, 58, 838, 425), fill=(18, 26, 48), outline=(212, 175, 55), width=2)
    draw.text((628, 66), "MISSION JEET FACULTY", fill=(212, 175, 55))
    if os.path.exists("faculty_standing.png"):
        sp = Image.open("faculty_standing.png").convert("RGBA")
        sp.thumbnail((210, 310))
        img.paste(sp, (615 + (210 - sp.width) // 2, 415 - sp.height), sp)
    else:
        cx = 720
        draw.rectangle((cx - 24, 315, cx - 4, 408), fill=(15, 23, 42))
        draw.rectangle((cx + 4, 315, cx + 24, 408), fill=(15, 23, 42))
        draw.polygon([(cx - 42, 185), (cx + 42, 185), (cx + 34, 318), (cx - 34, 318)], fill=(30, 58, 138), outline=(212, 175, 55))
        draw.ellipse((cx - 28, 112, cx + 28, 174), fill=(241, 194, 125), outline=(212, 175, 55), width=2)


def generate_manim_video(client, question_data: dict, q_num: int, language_choice: str = "English (Indian)", test_slug: str = "") -> str:
    cleanup_old_temp_files()
    os.makedirs("manim_temp", exist_ok=True)
    is_isl = "ISL" in language_choice
    if is_isl and test_slug:
        real_isl = os.path.join("isl_videos", test_slug, f"q{q_num}.mp4")
        if os.path.exists(real_isl):
            return os.path.abspath(real_isl)
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", language_choice)[:10]
    file_tag = f"q{q_num}_{lang_slug}"


def draw_faculty_panel(img: Image.Image, draw: ImageDraw.Draw, frame_idx: int, is_isl: bool, active_word: str):
    if is_isl:
        draw_woman_isl(img, draw, frame_idx, active_word)
        return
    draw.rectangle((602, 58, 838, 425), fill=(18, 26, 48), outline=(212, 175, 55), width=2)
    draw.text((628, 66), "MISSION JEET FACULTY", fill=(212, 175, 55))
    if os.path.exists("faculty_standing.png"):
        sp = Image.open("faculty_standing.png").convert("RGBA")
        sp.thumbnail((210, 310))
        img.paste(sp, (615 + (210 - sp.width) // 2, 415 - sp.height), sp)
    else:
        cx = 720
        draw.rectangle((cx - 24, 315, cx - 4, 408), fill=(15, 23, 42))
        draw.rectangle((cx + 4, 315, cx + 24, 408), fill=(15, 23, 42))
        draw.polygon([(cx - 42, 185), (cx + 42, 185), (cx + 34, 318), (cx - 34, 318)], fill=(30, 58, 138), outline=(212, 175, 55))
        draw.ellipse((cx - 28, 112, cx + 28, 174), fill=(241, 194, 125), outline=(212, 175, 55), width=2)


def generate_manim_video(client, question_data: dict, q_num: int, language_choice: str = "English (Indian)", test_slug: str = "") -> str:
    cleanup_old_temp_files()
    os.makedirs("manim_temp", exist_ok=True)
    is_isl = "ISL" in language_choice
    if is_isl and test_slug:
        real_isl = os.path.join("isl_videos", test_slug, f"q{q_num}.mp4")
        if os.path.exists(real_isl):
            return os.path.abspath(real_isl)
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", language_choice)[:10]
    file_tag = f"q{q_num}_{lang_slug}"
    plan = generate_localized_teaching_plan(client, question_data, language_choice)
    c_title = plan.get("concept_title", "Core JEE Concept")
    c_text = plan.get("concept_teaching", "")
    steps = plan.get("solution_steps", question_data.get("step_by_step_solution", []))
    narration = f"{c_text} Now let us solve the question. " + " ".join(steps)
    audio_path = create_voiceover_audio(narration, file_tag, language_choice, q_num=q_num)
    total_dur = get_audio_duration_sec(audio_path, len(narration.split()))
    slides_data = [("PART 1: CONCEPT CLARITY", f"{c_title}\n\n{c_text}")]
    for idx, s in enumerate(steps, 1):
        slides_data.append((f"PART 2: SOLUTION STEP {idx} OF {len(steps)}", f"Step {idx}: {s}"))
    phases = 12 if is_isl else 1
    fps = "12" if is_isl else "6"
    sub_dur = round(total_dur / (len(slides_data) * phases), 3)
    concat_txt = os.path.abspath(f"manim_temp/concat_{file_tag}.txt")
    slide_paths = []
    gf = 0
    for i, (label, body) in enumerate(slides_data):
        kws = [w for w in re.findall(r"[A-Za-z0-9]+", body) if len(w) >= 3] or ["CONCEPT"]
        for p in range(phases):
            img = Image.new("RGB", (854, 480), color=(11, 19, 43))
            d = ImageDraw.Draw(img)
            d.rectangle((12, 12, 842, 468), outline=(212, 175, 55), width=3)
            d.text((32, 24), f"PRAHAR TEST SERIES  |  Q{q_num}  |  {label}", fill=(212, 175, 55))
            d.line((24, 50, 830, 50), fill=(212, 175, 55), width=1)
            d.rectangle((24, 58, 592, 425), fill=(20, 29, 54), outline=(59, 130, 246), width=1)
            d.text((42, 78), textwrap.fill(body, width=54), fill=(255, 255, 255))
            d.text((32, 438), f"Mode: {language_choice}  •  Mission JEET Faculty", fill=(148, 163, 184))
            draw_faculty_panel(img, d, gf, is_isl, kws[(p // 2) % len(kws)])
            gf += 1
            sp = os.path.abspath(f"manim_temp/slide_{file_tag}_{i}_{p}.png")
            img.save(sp)
            slide_paths.append(sp)
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sp in slide_paths:
            f.write(f"file '{sp.replace(chr(92), '/')}'\nduration {sub_dur}\n")
        f.write(f"file '{slide_paths[-1].replace(chr(92), '/')}'\n")
    final_vid = os.path.abspath(f"manim_temp/final_{file_tag}.mp4")
    ffmpeg_bin = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    subprocess.run([ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-i", os.path.abspath(audio_path), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-r", fps, "-c:a", "aac", "-shortest", final_vid], capture_output=True)
    return final_vid
