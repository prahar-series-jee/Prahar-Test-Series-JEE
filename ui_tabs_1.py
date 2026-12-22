import os
import hmac
import streamlit as st

def render_calendar_tab():
    st.subheader("📅 Prahar 2027 Official All-India JEE Test Calendar")
    schedule = [
        {"Date": "Jan 10, 2027", "Test": "Prahar Full Syllabus Mock #1 (JEE Main Pattern)", "Mode": "300 Marks • 3 Hrs"},
        {"Date": "Jan 24, 2027", "Test": "Prahar Grand Shift-Simulator #2 (2010–2027 PYQ Mix)", "Mode": "300 Marks • 3 Hrs"},
        {"Date": "Feb 14, 2027", "Test": "Prahar Rank-Booster Paper #3 (High-Trap Numericals)", "Mode": "300 Marks • 3 Hrs"},
        {"Date": "Mar 21, 2027", "Test": "Prahar JEE Advanced Paper 1 & 2 Simulation", "Mode": "360 Marks • 6 Hrs"},
        {"Date": "Apr 18, 2027", "Test": "All-India Final Prahar Showdown (AIR Predictor)", "Mode": "360 Marks • 6 Hrs"},
    ]
    st.table(schedule)

def render_leaderboard_tab(guest_uid: str):
    st.subheader("🏆 All-India Prahar Rank Leaderboard (Live AIR Percentile)")
    rows = [
        {"AIR": 1, "Student": "Aarav Sharma (Kota)", "Score": "292 / 300", "Accuracy": "98.6%", "Percentile": "99.99"},
        {"AIR": 2, "Student": "Sneha Verma (Prayagraj)", "Score": "285 / 300", "Accuracy": "97.2%", "Percentile": "99.97"},
        {"AIR": 3, "Student": "Rohan Kulkarni (Pune)", "Score": "279 / 300", "Accuracy": "96.0%", "Percentile": "99.94"},
        {"AIR": 14, "Student": f"You ({guest_uid})", "Score": "Attempt Mock to Rank", "Accuracy": "—", "Percentile": "Live"},
    ]
    st.table(rows)

def render_admin_studio_tab(api_key: str):
    st.subheader("🔒 Faculty / Admin Secret Studio (Mission JEET)")
    pwd = st.text_input("Enter Admin Password:", type="password", key="studio_pwd")
    sec = st.secrets.get("ADMIN_PASSWORD", "")
    if sec and pwd and hmac.compare_digest(str(pwd), str(sec)):
        st.success("✅ Authenticated as Mission JEET Senior Faculty / Admin!")
        mj_url = st.text_input("Default MJ Tutor Video URL (YouTube / MP4):", value=st.session_state.get("mj_faculty_default_video", ""))
        if mj_url:
            st.session_state["mj_faculty_default_video"] = mj_url
            st.info("MJ Tutor Video URL is now active across all solution boxes!")
        pdf = st.file_uploader("Upload Official PYQ / Trend Syllabus PDF:", type=["pdf"], key="studio_pdf")
        if pdf:
            st.success(f"Uploaded '{pdf.name}' to Prahar Faculty Vault!")
    else:
        st.warning("Enter your secret `ADMIN_PASSWORD` from `.streamlit/secrets.toml` to unlock Faculty Controls.")
