import os
import io
import hmac
import textwrap
from datetime import date, timedelta
import streamlit as st
from PIL import Image as PILImage, ImageDraw
from google import genai
import database as db

def _get_isl_woman_visual() -> bytes:
    custom_path = os.path.join(os.path.dirname(__file__), "assets", "isl_woman.png")
    if os.path.exists(custom_path):
        with open(custom_path, "rb") as f:
            return f.read()
    img = PILImage.new("RGBA", (320, 320), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((10, 10, 310, 310), radius=28, fill=(22, 33, 62, 255), outline=(212, 175, 55, 255), width=4)
    draw.ellipse((112, 42, 208, 138), fill=(30, 41, 59, 255))
    draw.ellipse((126, 56, 194, 128), fill=(241, 194, 155, 255))
    draw.rounded_rectangle((84, 142, 236, 248), radius=42, fill=(59, 130, 246, 255))
    draw.ellipse((68, 168, 114, 214), fill=(241, 194, 155, 255), outline=(212, 175, 55, 255), width=3)
    draw.ellipse((206, 168, 252, 214), fill=(241, 194, 155, 255), outline=(212, 175, 55, 255), width=3)
    draw.rectangle((24, 256, 296, 296), fill=(212, 175, 55, 255))
    draw.text((54, 269), "ISL INTERPRETER MODE", fill=(11, 19, 43, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def render_handwritten_sheet(solution_text: str, q_num: int, lang: str, api_key: str) -> bytes:
    clean_text = (solution_text or "Step-by-step solution will appear here.").strip()
    lines = []
    for para in clean_text.splitlines():
        lines.extend(textwrap.wrap(para, width=78) or [""])
    lines = lines[:18]
    height = max(340, 120 + len(lines) * 26)
    img = PILImage.new("RGB", (860, height), color=(253, 251, 243))
    draw = ImageDraw.Draw(img)
    draw.rectangle((12, 12, 848, height - 12), outline=(212, 175, 55), width=3)
    draw.text((40, 28), f"PRAHAR TEST SERIES | Q.{q_num} SOLUTION SHEET ({lang})", fill=(30, 58, 138))
    y = 82
    for line in lines:
        draw.text((40, y), line, fill=(15, 23, 42))
        y += 26
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def render_video_section(q: dict, idx: int, api_key: str, test_slug: str, vid_lang: str):
    st.markdown("---")
    st.markdown(f"#### Accessible ISL Interpreter & Visual Walkthrough ({vid_lang})")
    cache_key = f"vid_walk_{test_slug}_{idx}_{vid_lang}"
    if st.button(f"Launch ISL + {vid_lang} Visual Solution", key=f"btn_vid_{test_slug}_{idx}_{vid_lang}", type="primary"):
        if not api_key:
            st.error("API key missing.")
            return
        with st.spinner(f"Preparing ISL Sign Cues & {vid_lang} Visual Board..."):
            client = genai.Client(api_key=api_key)
            prompt = f"Create an Indian Sign Language (ISL) gesture cue guide and step-by-step JEE solution in {vid_lang} for: {q.get('question_text', '')}"
            try:
                st.session_state[cache_key] = client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text
            except Exception as exc:
                st.session_state[cache_key] = f"Error: {exc}"
    if cache_key in st.session_state:
        c1, c2 = st.columns([1, 2.5])
        c1.image(_get_isl_woman_visual(), caption="ISL Visual Interpreter Guide", use_container_width=True)
        c2.markdown(st.session_state[cache_key])

def render_planner_tab():
    st.subheader("Mission JEET Smart JEE Study & Revision Planner")
    exam_date = st.date_input("Target Exam Date:", value=date.today() + timedelta(days=45), key="plan_date")
    days_left = max(1, (exam_date - date.today()).days)
    st.metric("Days Remaining", f"{days_left} Days")
    if "planner_tasks" not in st.session_state:
        st.session_state.planner_tasks = ["Physics: 25 PYQs", "Chemistry: NCERT + 20 Mechanisms", "Maths: 20 Integration PYQs"]
    for i, t in enumerate(st.session_state.planner_tasks):
        st.checkbox(t, key=f"ptask_{i}")

def render_rank_tab():
    st.subheader("All-India Prahar Rank Leaderboard")
    rows = db.get_leaderboard() if hasattr(db, "get_leaderboard") else []
    if len(rows) == 0:
        st.info("Complete any Mock Test to claim Rank #1 on the Leaderboard!")
        return
    st.dataframe(rows, use_container_width=True)

def render_admin_tab(api_key: str, admin_secret: str):
    st.subheader("Prahar Faculty & Admin Control Room")
    entered = st.text_input("Enter Admin Password:", type="password", key="admin_pwd_box")
    secret_val = admin_secret or st.secrets.get("ADMIN_PASSWORD", "")
    if not secret_val or not entered or not hmac.compare_digest(str(entered), str(secret_val)):
        st.info("Enter your Admin Password to unlock Faculty Controls.")
        return
    st.success("Admin Verified! Welcome to Prahar Control Room.")
