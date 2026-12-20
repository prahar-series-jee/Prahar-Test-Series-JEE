import re
import json
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

def _parse_json(raw: str):
    c = raw.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', c))

def render_interactive_3d_canvas(sim_type: str = "3D Projectile & Lorentz Force"):
    s1 = "<" + 'script src="https://cloudflare.com"></' + "script>"
    s2, s3 = "<" + "script>", "<" + "/script>"
    html = f"""<div style="background:#0b132b;border:2px solid #d4af37;border-radius:12px;padding:12px;color:#fff;font-family:sans-serif;">
    <div style="display:flex;justify-content:space-between;margin-bottom:8px;"><strong style="color:#d4af37;">{sim_type}</strong>
    <button id="bp" style="background:#d4af37;color:#0b132b;border:none;padding:4px 12px;border-radius:6px;font-weight:bold;">Play / Pause</button></div>
    <div style="display:flex;gap:12px;font-size:13px;margin-bottom:8px;">
    <label>v0: <input id="vS" type="range" min="4" max="20" value="12"></label>
    <label>Angle: <input id="aS" type="range" min="15" max="80" value="45"></label>
    <label>Z-Field: <input id="zS" type="range" min="-5" max="5" value="2"></label></div>
    <div id="c3d" style="width:100%;height:330px;border-radius:8px;overflow:hidden;"></div></div>{s1}{s2}
    const box=document.getElementById("c3d"),scene=new THREE.Scene();scene.background=new THREE.Color(0x0f172a);
    const cam=new THREE.PerspectiveCamera(50,box.clientWidth/330,0.1,1000);cam.position.set(16,12,24);cam.lookAt(0,3,0);
    const ren=new THREE.WebGLRenderer({{antialias:true}});ren.setSize(box.clientWidth,330);box.appendChild(ren.domElement);
    scene.add(new THREE.GridHelper(30,30,0xd4af37,0x1e293b));scene.add(new THREE.AxesHelper(8));
    scene.add(new THREE.AmbientLight(0xffffff,1.2));
    const ball=new THREE.Mesh(new THREE.SphereGeometry(0.55,20,20),new THREE.MeshBasicMaterial({{color:0xfacc15}}));scene.add(ball);
    const vArr=new THREE.ArrowHelper(new THREE.Vector3(1,1,0).normalize(),ball.position,3.5,0x38bdf8);scene.add(vArr);
    const fArr=new THREE.ArrowHelper(new THREE.Vector3(0,-1,0),ball.position,3,0xf43f5e);scene.add(fArr);
    let play=true,t=0;const vS=document.getElementById("vS"),aS=document.getElementById("aS"),zS=document.getElementById("zS");
    document.getElementById("bp").onclick=()=>play=!play;[vS,aS,zS].forEach(e=>e.oninput=()=>t=0);
    (function anim(){{requestAnimationFrame(anim);if(play){{const v=Number(vS.value),th=Number(aS.value)*Math.PI/180,bz=Number(zS.value)*0.25;
    const x=v*Math.cos(th)*t-8,y=Math.max(0.55,v*Math.sin(th)*t-4.9*t*t+0.55),z=bz*t*t;ball.position.set(x,y,z);
    vArr.position.copy(ball.position);fArr.position.copy(ball.position);t+=0.025;if(y<=0.55&&t>0.2)t=0;}}ren.render(scene,cam);}})();{s3}"""
    components.html(html, height=420)

def render_wrong_answer_and_practice(q: dict, user_idx: int, api_key: str, lang: str, key_prefix: str = "diag"):
    opts, c_idx = q.get("options", list()), q.get("correct_option_index", 0)
    chosen = opts[user_idx] if 0 <= user_idx < len(opts) else "Skipped"
    ck = f"{key_prefix}_fix_{hash(q.get('question_text', ''))}_{user_idx}_{lang}"
    if st.button("🔍 Diagnose Mistake + 3 Similar JEE Questions", key=f"b_{ck}", type="primary") and api_key:
        with st.spinner(f"Analyzing trap & creating 3 practice questions in {lang}..."):
            prompt = (
                f"In {lang}, explain why '{chosen}' is wrong for: {q.get('question_text', '')}. "
                f"Return JSON with keys: 'why_wrong' (string) and 'similar' (list of 3 dicts with question_text, options, correct_option_index, hint)."
            )
            with genai.Client(api_key=api_key) as client:
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                st.session_state[ck] = _parse_json(resp.text)

    if ck in st.session_state:
        d = st.session_state[ck]
        st.error(d.get("why_wrong", ""))
        for i, pq in enumerate(d.get("similar", list()), 1):
            st.markdown(f"**Practice Q{i}:** {pq.get('question_text', '')}")
            ans = st.radio("Pick:", pq.get("options", list()), index=None, key=f"{ck}_p{i}")
            if ans:
                ok = pq.get("options", list()).index(ans) == pq.get("correct_option_index", 0)
                st.success(f"Correct! {pq.get('hint', '')}") if ok else st.warning(f"Try again! Hint: {pq.get('hint', '')}")

def render_3d_lab_tab(api_key: str, selected_language: str):
    st.subheader("🧊 Interactive 3D Physics & Vector Concept Lab")
    sim = st.selectbox("Select 3D Model:", ["3D Projectile & Cross-Field", "3D Lorentz Force (v x B)", "3D Torque (r x F)"])
    render_interactive_3d_canvas(sim)
    sq = {
        "question_text": "Particle projected at 12 m/s, 45 deg in XY-plane with uniform +Z field. Horizontal X-range:",
        "options": ["Increases", "Remains independent of Z-field", "Becomes zero", "Doubles"],
        "correct_option_index": 1,
    }
    st.markdown(f"**Quick Concept Check:** {sq['question_text']}")
    pick = st.radio("Your Answer:", sq["options"], index=None, key="lab3d_q")
    if pick:
        idx = sq["options"].index(pick)
        st.success("Spot on! X-motion is independent of Z-acceleration.") if idx == 1 else render_wrong_answer_and_practice(sq, idx, api_key, selected_language, "l3d")
