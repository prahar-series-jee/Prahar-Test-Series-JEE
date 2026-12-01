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

def get_faculty_sprite():
    global _CACHED_FACULTY_IMG
    if not os.path.exists("faculty_standing.png"):
        return None
    if _CACHED_FACULTY_IMG is None:
        _CACHED_FACULTY_IMG = Image.open("faculty_standing.png").convert("RGBA")
    img_copy = _CACHED_FACULTY_IMG.copy()
    img_copy.thumbnail((210, 310))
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
    return ordered if ordered else ["gemini-3.8-flash"]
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
    wav_path = os.path.abspath(f"manim_temp/audio_{file_tag}.wav")
    voice_id = VOICE_MAP.get(language_choice, "en-IN-PrabhatNeural")
    try:
        async def _tts():
            communicate = edge_tts.Communicate(script_text[:500], voice_id, rate="+10%", pitch="-2Hz")
            await communicate.save(mp3_path)
        asyncio.run(_tts())
        if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 500:
            return mp3_path
    except Exception:
        pass
    import pyttsx3
    engine = pyttsx3.init()
    engine.setProperty("rate", 170)
    engine.save_to_file(script_text[:500], wav_path)
    engine.runAndWait()
    return wav_path

def draw_articulated_hand(draw: ImageDraw.Draw, cx: int, cy: int, char: str, mirror: bool = False):
    profile = ISL_HANDSHAPES.get(char.upper(), (1, 1, 1, 1, 1, False, -10))
    thumb_ext, idx_ext, mid_ext, ring_ext, pinky_ext, two_hand, _ = profile
    skin = (242, 194, 138)
    outline = (150, 95, 45)
    draw.rounded_rectangle((cx - 14, cy - 10, cx + 14, cy + 15), radius=5, fill=skin, outline=outline, width=2)
    finger_specs = [(-11, idx_ext, 20), (-4, mid_ext, 24), (4, ring_ext, 21), (11, pinky_ext, 17)]
    if mirror:
        finger_specs = [(-fx, ext, length) for fx, ext, length in finger_specs]
    for fx, is_open, full_len in finger_specs:
        if is_open:
            draw.rounded_rectangle((cx + fx - 3, cy - 10 - full_len, cx + fx + 3, cy - 8), radius=2, fill=skin, outline=outline, width=1)
        else:
            draw.ellipse((cx + fx - 3, cy - 12, cx + fx + 3, cy - 4), fill=skin, outline=outline, width=1)
    t_dir = 1 if mirror else -1
    if thumb_ext:
        draw.line((cx + t_dir * 13, cy + 4, cx + t_dir * 25, cy - 7), fill=skin, width=6)
    else:
        draw.line((cx + t_dir * 12, cy + 3, cx + t_dir * 3, cy + 1), fill=skin, width=5)
    return two_hand

def draw_continuous_isl_signer(draw: ImageDraw.Draw, frame_idx: int, active_word: str):
    draw.rectangle((602, 58, 838, 425), fill=(15, 23, 42), outline=(74, 222, 128), width=2)
    draw.text((622, 66), "ISL HUMAN INTERPRETER", fill=(74, 222, 128))
    clean_word = re.sub(r"[^A-Za-z0-9]", "", active_word).upper() or "CONCEPT"
    active_char = clean_word[frame_idx % len(clean_word)]
    profile = ISL_HANDSHAPES.get(active_char, (1, 1, 1, 1, 1, True, -12))
    two_hand = profile
    arm_y_shift = profile
    wave_x = int(14 * math.sin(frame_idx * 1.1))
    wave_y = int(10 * math.cos(frame_idx * 1.1)) + arm_y_shift
    cx = 720
    draw.polygon([(cx - 48, 175), (cx + 48, 175), (cx + 42, 345), (cx - 42, 345)], fill=(17, 24, 39), outline=(74, 222, 128))
    draw.polygon([(cx - 14, 175), (cx + 14, 175), (cx, 205)], fill=(242, 194, 138))
    draw.ellipse((cx - 26, 98, cx + 26, 160), fill=(242, 194, 138), outline=(212, 175, 55), width=2)
    draw.pieslice((cx - 28, 92, cx + 28, 132), start=180, end=360, fill=(24, 24, 27))
    brow_y = 117 if frame_idx % 2 == 0 else 114
    draw.line((cx - 16, brow_y, cx - 6, brow_y), fill=(24, 24, 27), width=2)
    draw.line((cx + 6, brow_y, cx + 16, brow_y), fill=(24, 24, 27), width=2)
    draw.ellipse((cx - 13, 122, cx - 8, 127), fill=(15, 23, 42))
    draw.ellipse((cx + 8, 122, cx + 13, 127), fill=(15, 23, 42))
    draw.arc((cx - 9, 136, cx + 9, 149), start=15, end=165, fill=(120, 40, 40), width=2)
    l_hand_pos = (cx - 28 + wave_x, 245 + wave_y)
    r_hand_pos = (cx + 28 - wave_x, 245 + (wave_y if two_hand else -wave_y // 2))
    draw.line([(cx - 46, 185), (cx - 66, 245 + wave_y // 2), l_hand_pos], fill=(17, 24, 39), width=14)
    draw.line([(cx + 46, 185), (cx + 66, 245 - wave_y // 2), r_hand_pos], fill=(17, 24, 39), width=14)
    draw_articulated_hand(draw, l_hand_pos, l_hand_pos, active_char, mirror=False)
    draw_articulated_hand(draw, r_hand_pos, r_hand_pos, active_char if two_hand else "B", mirror=True)
    draw.rectangle((610, 352, 830, 418), fill=(11, 19, 43), outline=(212, 175, 55), width=1)
    draw.text((620, 360), f"SIGNING: {clean_word[:12]}", fill=(74, 222, 128))
    draw.text((620, 384), f"ISL Handshape: [{active_char}]", fill=(212, 175, 55))

def draw_standing_faculty(img: Image.Image, draw: ImageDraw.Draw, frame_idx: int, is_isl: bool, active_word: str):
    if is_isl:
        draw_continuous_isl_signer(draw, frame_idx, active_word)
        return
    draw.rectangle((602, 58, 838, 425), fill=(18, 26, 48), outline=(212, 175, 55), width=2)
    draw.text((628, 66), "MISSION JEET FACULTY", fill=(212, 175, 55))
    teacher_img = get_faculty_sprite()
    if teacher_img is not None:
        tx = 615 + (210 - teacher_img.width) // 2
        ty = 415 - teacher_img.height
        img.paste(teacher_img, (tx, ty), teacher_img)
        draw.ellipse((805, 88, 821, 104), fill=(74, 222, 128) if frame_idx % 2 == 0 else (212, 175, 55))
    else:
        cx = 720
        draw.rectangle((cx - 24, 315, cx - 4, 408), fill=(15, 23, 42))
        draw.rectangle((cx + 4, 315, cx + 24, 408), fill=(15, 23, 42))
        draw.polygon([(cx - 42, 185), (cx + 42, 185), (cx + 34, 318), (cx - 34, 318)], fill=(30, 58, 138), outline=(212, 175, 55))
        draw.ellipse((cx - 28, 112, cx + 28, 174), fill=(241, 194, 125), outline=(212, 175, 55), width=2)
def generate_manim_video(client, question_data: dict, q_num: int, language_choice: str = "English (Indian)") -> str:
    os.makedirs("manim_temp", exist_ok=True)
    is_isl = "ISL" in language_choice
    lang_slug = re.sub(r"[^a-zA-Z0-9]", "", language_choice)[:10]
    file_tag = f"q{q_num}_{lang_slug}"
    plan = generate_localized_teaching_plan(client, question_data, language_choice)
    concept_title = plan.get("concept_title", "Core JEE Concept")
    concept_text = plan.get("concept_teaching", "")
    steps = plan.get("solution_steps", question_data.get("step_by_step_solution", []))
    full_narration = f"{concept_text} Now let us solve the question. " + " ".join(steps)
    audio_path = create_voiceover_audio(full_narration, file_tag, language_choice, q_num=q_num)
    audio_clip = AudioFileClip(audio_path)
    total_duration = max(4.0, round(audio_clip.duration, 2))
    audio_clip.close()
    slides_data = [("PART 1: CONCEPT CLARITY", f"{concept_title}\n\n{concept_text}")]
    for idx, s in enumerate(steps, 1):
        slides_data.append((f"PART 2: SOLUTION STEP {idx} OF {len(steps)}", f"Step {idx}: {s}"))
    phases_per_slide = 6 if is_isl else 1
    sub_duration = round(total_duration / (len(slides_data) * phases_per_slide), 3)
    concat_txt_path = os.path.abspath(f"manim_temp/concat_{file_tag}.txt")
    slide_paths = []
    global_frame = 0
    for i, (stage_label, body_text) in enumerate(slides_data):
        keywords = [w for w in re.findall(r"[A-Za-z0-9]+", body_text) if len(w) >= 3] or ["CONCEPT"]
        for phase in range(phases_per_slide):
            key_w = keywords[phase % len(keywords)]
            img = Image.new("RGB", (854, 480), color=(11, 19, 43))
            draw = ImageDraw.Draw(img)
            draw.rectangle((12, 12, 842, 468), outline=(212, 175, 55), width=3)
            draw.text((32, 24), f"PRAHAR TEST SERIES  |  Q{q_num}  |  {stage_label}", fill=(212, 175, 55))
            draw.line((24, 50, 830, 50), fill=(212, 175, 55), width=1)
            draw.rectangle((24, 58, 592, 425), fill=(20, 29, 54), outline=(59, 130, 246), width=1)
            draw.text((42, 78), textwrap.fill(body_text, width=54), fill=(255, 255, 255))
            draw.text((32, 438), f"Mode: {language_choice}  •  Mission JEET Faculty", fill=(148, 163, 184))
            draw_standing_faculty(img, draw, global_frame, is_isl, key_w)
            global_frame += 1
            slide_img = os.path.abspath(f"manim_temp/slide_{file_tag}_{i}_{phase}.png")
            img.save(slide_img)
            slide_paths.append(slide_img)
    with open(concat_txt_path, "w", encoding="utf-8") as f:
        for sp in slide_paths:
            safe_p = sp.replace("\\", "/")
            f.write(f"file '{safe_p}'\n")
            f.write(f"duration {sub_duration}\n")
        f.write(f"file '{slide_paths[-1].replace(chr(92), '/')}'\n")
    final_video = os.path.abspath(f"manim_temp/final_{file_tag}.mp4")
    cmd = [
        (__import__("imageio_ffmpeg").get_ffmpeg_exe()), "-y", "-f", "concat", "-safe", "0", "-i", concat_txt_path,
        "-i", os.path.abspath(audio_path),
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-r", "6",
        "-c:a", "aac", "-shortest", final_video
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode == 0 and os.path.exists(final_video):
        return final_video
    from moviepy import ImageClip, concatenate_videoclips
    clips = [ImageClip(sp).with_duration(sub_duration) for sp in slide_paths]
    video = concatenate_videoclips(clips, method="compose")
    aud = AudioFileClip(audio_path)
    final_clip = video.with_audio(aud)
    final_clip.write_videofile(final_video, fps=6, codec="libx264", audio_codec="aac", preset="ultrafast", logger=None)
    video.close()
    aud.close()
    final_clip.close()
    return final_video

def slice_faculty_discussion_video(full_video_path: str, test_slug: str, timestamp_map: dict) -> int:
    out_dir = os.path.join("faculty_videos", test_slug)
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

def auto_detect_timestamps_with_ai(client, full_video_path: str, num_questions: int) -> dict:
    uploaded_file = client.files.upload(file=full_video_path)
    while uploaded_file.state.name == "PROCESSING":
        time.sleep(3)
        uploaded_file = client.files.get(name=uploaded_file.name)
    prompt = (
        f"Watch and listen to this Mission JEET Faculty test discussion video covering {num_questions} questions. "
        "Identify the exact start time (in seconds) and end time (in seconds) where the faculty explains each question (Q1, Q2, etc.). "
        'Return ONLY valid JSON mapping question number as string to [start_seconds, end_seconds], e.g.: {"1":, "2":}'
    )
    for model_name in get_available_models(client):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[uploaded_file, prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1),
            )
            raw_map = json.loads(response.text)
            return {int(k): (float(v), float(v)) for k, v in raw_map.items() if isinstance(v, list) and len(v) >= 2}
        except Exception:
            continue
    return {}
