from datetime import date
import streamlit as st
import streamlit.components.v1 as components

CLASS_TARGETS = {
    "Class 12 (Target: JEE 2027)": ("JEE Main 2027 (Session 1)", date(2027, 1, 22)),
    "Dropper / Repeater (Target: JEE 2027)": ("JEE Main 2027 (Session 1)", date(2027, 1, 22)),
    "Class 11 (Target: JEE 2028)": ("JEE Main 2028 (Session 1)", date(2028, 1, 20)),
    "Class 10 Foundation (Target: JEE 2029)": ("JEE Main 2029 (Session 1)", date(2029, 1, 20)),
}

QUESTS = [
    "🔥 Solve 25 PYQs (2010–2026) with zero silly errors",
    "⚡ Revise 1 Formula & NTA Trap Flashcard Deck",
    "🧊 Complete 1 Interactive 3D Physics Concept Check",
    "🎯 Attempt 1 Prahar Predicted Set & review every mistake",
]

def render_right_panel_countdown_and_quests():
    st.markdown("### 🎓 Select Your Current Class")
    selected_class = st.selectbox(
        "Choose Class / Target Batch:",
        list(CLASS_TARGETS.keys()),
        index=0,
        key="student_current_class",
    )
    exam_name, exam_dt = CLASS_TARGETS[selected_class]
    days_left = max(0, (exam_dt - date.today()).days)

    st.markdown(
        f'<div style="background:#131c31;border:2px solid #d4af37;border-radius:12px;padding:14px;text-align:center;margin:8px 0;">'
        f'<div style="color:#94a3b8;font-size:13px;">{exam_name}</div>'
        f'<div style="color:#d4af37;font-size:30px;font-weight:900;">{days_left} DAYS LEFT</div>'
        f'<div style="color:#38bdf8;font-size:12px;">Exam Date: {exam_dt.strftime("%d %b %Y")} • Launch: 01 Jan 2027</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown("### 🏆 Daily Motivational Quests")
    done = 0
    for idx, q_txt in enumerate(QUESTS):
        if st.checkbox(q_txt, key=f"r_quest_{idx}"):
            done += 1
    st.progress(done / len(QUESTS))
    if done == len(QUESTS):
        st.success("🌟 All Quests Complete! +100 AIR XP Earned!")
    else:
        st.caption(f"Completed: **{done}/{len(QUESTS)} Quests** • Stay consistent for IIT!")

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
