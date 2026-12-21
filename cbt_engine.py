from datetime import date
import streamlit as st
import streamlit.components.v1 as components

TARGET_EXAMS = {
    "Class 12 / Dropper (Target: JEE 2027)": ("JEE Main 2027 (Session 1)", date(2027, 1, 22)),
    "Class 11 (Target: JEE 2028)": ("JEE Main 2028 (Session 1)", date(2028, 1, 20)),
    "Class 10 Foundation (Target: JEE 2029)": ("JEE Main 2029 (Session 1)", date(2029, 1, 20)),
}

QUESTS = [
    "🔥 Solve 25 PYQs (2010–2026) with zero silly errors",
    "⚡ Revise 1 Formula & NTA Trap Flashcard Deck",
    "🧊 Complete 1 Interactive 3D Physics Concept Check",
    "🎯 Attempt 1 Prahar Predicted Set & review every mistake",
]

def render_sidebar_countdown_and_quests():
    st.markdown("### ⏳ Target JEE Countdown")
    cls = st.selectbox("🎓 Current Class:", list(TARGET_EXAMS.keys()), key="stu_class")
    exam_name, exam_dt = TARGET_EXAMS[cls]
    days_left = max(0, (exam_dt - date.today()).days)
    st.metric(label=exam_name, value=f"{days_left} Days Left", delta="Launch: Jan 1, 2027")

    st.markdown("### 🏆 Daily Motivational Quests")
    done = 0
    for idx, q_txt in enumerate(QUESTS):
        if st.checkbox(q_txt, key=f"quest_{idx}"):
            done += 1
    st.progress(done / len(QUESTS))
    if done == len(QUESTS):
        st.success("🌟 All Daily Quests Complete! +100 AIR XP Earned!")
    else:
        st.caption(f"Completed: **{done}/{len(QUESTS)} Quests** • Keep pushing for IIT!")

def render_live_cbt_timer(minutes: int = 180):
    s1, s2 = "<" + "script>", "<" + "/script>"
    components.html(
        f"""<div style="background:#131c31;border:2px solid #d4af37;border-radius:10px;padding:8px 16px;
        display:flex;justify-content:space-between;align-items:center;color:#f8fafc;font-family:monospace;">
        <span style="color:#d4af37;font-weight:bold;font-size:15px;">⏱️ NTA CBT LIVE TIMER</span>
        <span id="nta_clk" style="font-size:20px;font-weight:900;color:#38bdf8;">03:00:00</span></div>{s1}
        let sec={minutes}*60;setInterval(()=>{{if(sec>0)sec--;let h=String(Math.floor(sec/3600)).padStart(2,'0'),
        m=String(Math.floor((sec%3600)/60)).padStart(2,'0'),s=String(sec%60).padStart(2,'0');
        document.getElementById('nta_clk').innerText=h+':'+m+':'+s;}},1000);{s2}""",
        height=58,
    )

def render_nta_status_palette(qs: list):
    st.markdown("#### 🎛️ Standard NTA Question Status Palette")
    st.caption("🟩 Answered • 🟥 Not Answered • ⬜ Not Visited • 🟪 Marked for Review • 🟪✅ Answered & Marked")
    cols = st.columns(min(5, max(1, len(qs))))
    score, correct, wrong = 0, 0, 0
    for i, q in enumerate(qs):
        ans = st.session_state.get(f"mq_{i}")
        rev = st.session_state.get(f"rev_{i}", False)
        visited = st.session_state.get(f"vis_{i}", ans is not None or rev)
        if ans is not None and rev:
            badge = f"🟪✅ Q{i+1}"
        elif rev:
            badge = f"🟪 Q{i+1}"
        elif ans is not None:
            badge = f"🟩 Q{i+1}"
        elif visited:
            badge = f"🟥 Q{i+1}"
        else:
            badge = f"⬜ Q{i+1}"
        cols[i % len(cols)].markdown(f"**{badge}**")
        if ans is not None:
            if q.get("options", list()).index(ans) == q.get("correct_option_index", 0):
                score += 4
                correct += 1
            else:
                score -= 1
                wrong += 1
    return score, correct, wrong
