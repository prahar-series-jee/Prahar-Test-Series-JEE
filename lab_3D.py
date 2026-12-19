import re
import json
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

def _parse_safe_json(raw_text: str):
    fence = chr(96) * 3
    cleaned = raw_text.strip().replace(fence + "json", "").replace(fence, "").strip()
    cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
    return json.loads(cleaned)

def render_interactive_3d_canvas(sim_type: str = "Projectile & Lorentz Force 3D"):
    html_lines = [
        '<div style="background:#0b132b;border:2px solid #d4af37;border-radius:14px;padding:12px;color:#f8fafc;font-family:sans-serif;">',
        '<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:8px;">',
        f'<strong style="color:#d4af37;">3D Interactive Vector & Trajectory Lab ({sim_type})</strong>',
        '<div>',
        '<button id="btnPlay" style="background:#d4af37;color:#0b132b;border:none;padding:5px 12px;border-radius:6px;font-weight:bold;cursor:pointer;">Pause / Play</button>',
        '<button id="btnReset" style="background:#1e293b;color:#f8fafc;border:1px solid #d4af37;padding:5px 12px;border-radius:6px;cursor:pointer;">Reset View</button>',
        '</div></div>',
        '<div style="display:flex;flex-wrap:wrap;gap:14px;font-size:13px;margin-bottom:8px;">',
        '<label>Speed (v0): <input id="vSlider" type="range" min="4" max="20" value="12"> <span id="vVal">12</span> m/s</label>',
        '<label>Angle (deg): <input id="aSlider" type="range" min="15" max="80" value="45"> <span id="aVal">45</span></label>',
        '<label>Z-Field: <input id="zSlider" type="range" min="-5" max="5" value="2"> <span id="zVal">2</span></label>',
        '<label>Zoom: <input id="zoomSlider" type="range" min="10" max="45" value="24"></label>',
        '</div>',
        '<div id="canvas3d" style="width:100%;height:360px;border-radius:10px;overflow:hidden;"></div>',
        '<div style="font-size:12px;color:#cbd5e1;margin-top:6px;">Drag to Rotate 360 • Scroll or Slider to Zoom • <span style="color:#38bdf8;">Blue Arrow: Velocity</span> • <span style="color:#f43f5e;">Red Arrow: Net Force</span></div>',
        '</div>',
        '<script src="https://cloudflare.com"></script>',
        '<script>',
        'const box = document.getElementById("canvas3d");',
        'const scene = new THREE.Scene(); scene.background = new THREE.Color(0x0f172a);',
        'const camera = new THREE.PerspectiveCamera(50, box.clientWidth / 360, 0.1, 1000);',
        'camera.position.set(16, 12, 24); camera.lookAt(0, 3, 0);',
        'const renderer = new THREE.WebGLRenderer({ antialias: true }); renderer.setSize(box.clientWidth, 360); box.appendChild(renderer.domElement);',
        'scene.add(new THREE.GridHelper(30, 30, 0xd4af37, 0x1e293b)); scene.add(new THREE.AxesHelper(8));',
        'const light = new THREE.DirectionalLight(0xffffff, 1.2); light.position.set(10, 20, 10); scene.add(light); scene.add(new THREE.AmbientLight(0x94a3b8));',
        'const sphere = new THREE.Mesh(new THREE.SphereGeometry(0.55, 24, 24), new THREE.MeshStandardMaterial({ color: 0xfacc15, metalness: 0.3, roughness: 0.3 })); scene.add(sphere);',
        'const velArrow = new THREE.ArrowHelper(new THREE.Vector3(1,1,0).normalize(), sphere.position, 3.5, 0x38bdf8, 0.7, 0.4); scene.add(velArrow);',
        'const forceArrow = new THREE.ArrowHelper(new THREE.Vector3(0,-1,0), sphere.position, 3.0, 0xf43f5e, 0.7, 0.4); scene.add(forceArrow);',
        'let trailPts = []; const trailGeom = new THREE.BufferGeometry(); const trailLine = new THREE.Line(trailGeom, new THREE.LineBasicMaterial({ color: 0x4ade80 })); scene.add(trailLine);',
        'let playing = true, t = 0, rotY = 0.6, rotX = 0.35, dragging = false, prevX = 0, prevY = 0;',
        'const vS = document.getElementById("vSlider"), aS = document.getElementById("aSlider"), zS = document.getElementById("zSlider"), zmS = document.getElementById("zoomSlider");',
        'function resetSim() { t = 0; trailPts = []; document.getElementById("vVal").innerText = vS.value; document.getElementById("aVal").innerText = aS.value; document.getElementById("zVal").innerText = zS.value; }',
        '[vS, aS, zS].forEach(el => el.oninput = resetSim);',
        'document.getElementById("btnPlay").onclick = () => playing = !playing;',
        'document.getElementById("btnReset").onclick = () => { rotY = 0.6; rotX = 0.35; zmS.value = 24; resetSim(); };',
        'renderer.domElement.onmousedown = e => { dragging = true; prevX = e.clientX; prevY = e.clientY; };',
        'window.onmouseup = () => dragging = false;',
        'window.onmousemove = e => { if (!dragging) return; rotY -= (e.clientX - prevX) * 0.01; rotX = Math.max(0.05, Math.min(1.4, rotX + (e.clientY - prevY) * 0.01)); prevX = e.clientX; prevY = e.clientY; };',
        'renderer.domElement.onwheel = e => { e.preventDefault(); zmS.value = Math.max(10, Math.min(45, Number(zmS.value) + e.deltaY * 0.01)); };',
        'function animate() {',
        '  requestAnimationFrame(animate);',
        '  const r = Number(zmS.value);',
        '  camera.position.set(r * Math.sin(rotY) * Math.cos(rotX), r * Math.sin(rotX), r * Math.cos(rotY) * Math.cos(rotX));',
        '  camera.lookAt(0, 3, 0);',
        '  if (playing) {',
        '    const v0 = Number(vS.value), th = Number(aS.value) * Math.PI / 180, bz = Number(zS.value) * 0.25;',
        '    const x = v0 * Math.cos(th) * t - 8; const y = Math.max(0.55, v0 * Math.sin(th) * t - 4.9 * t * t + 0.55); const z = bz * t * t;',
        '    sphere.position.set(x, y, z);',
        '    const vx = v0 * Math.cos(th), vy = v0 * Math.sin(th) - 9.8 * t, vz = 2 * bz * t;',
        '    const vVec = new THREE.Vector3(vx, vy, vz); velArrow.position.copy(sphere.position);',
        '    if (vVec.length() > 0.1) { velArrow.setDirection(vVec.clone().normalize()); velArrow.setLength(Math.min(5, vVec.length() * 0.3)); }',
        '    const fVec = new THREE.Vector3(0, -9.8, 2 * bz); forceArrow.position.copy(sphere.position);',
        '    forceArrow.setDirection(fVec.clone().normalize()); forceArrow.setLength(3.2);',
        '    trailPts.push(sphere.position.clone()); trailGeom.setFromPoints(trailPts);',
        '    t += 0.025; if (y <= 0.55 && t > 0.2) resetSim();',
        '  }',
        '  renderer.render(scene, camera);',
        '}',
        'animate();',
        '</script>',
    ]
    components.html("\n".join(html_lines), height=455)

def render_wrong_answer_and_practice(q: dict, user_choice_idx: int, api_key: str, selected_language: str, key_prefix: str = "diag"):
    opts = q.get("options", [])
    corr_idx = q.get("correct_option_index", 0)
    chosen_txt = opts[user_choice_idx] if 0 <= user_choice_idx < len(opts) else "Not Attempted"
    corr_txt = opts[corr_idx] if 0 <= corr_idx < len(opts) else ""

    st.markdown("#### 🔍 Why Your Answer Was Wrong + Targeted Similar Practice Questions")
    cache_key = f"{key_prefix}_wrong_fix_{hash(q.get('question_text', ''))}_{user_choice_idx}_{selected_language}"

    if st.button("Diagnose My Mistake & Give 3 Similar JEE Practice Questions", key=f"btn_{cache_key}", type="primary"):
        if not api_key:
            st.error("API key missing.")
            return
        with st.spinner(f"Analyzing mistake & generating similar practice questions in {selected_language}..."):
            client = genai.Client(api_key=api_key)
            prompt = (
                f"You are Senior Mission JEET Faculty mentoring a JEE aspirant in {selected_language}.\n"
                f"Question: {q.get('question_text', '')}\n"
                f"Student Selected Option: {chosen_txt}\n"
                f"Correct Option: {corr_txt}\n\n"
                f"Return ONLY valid JSON with keys:\n"
                f"1. 'why_wrong': Clear 3-bullet breakdown of the exact misconception or NTA trap that leads to '{chosen_txt}', and how to avoid it.\n"
                f"2. 'similar_questions': List of 3 original JEE practice questions testing the exact same concept with changed values/angles, each having: 'question_text', 'options' (4 strings), 'correct_option_index' (0-3), 'short_hint'."
            )
            try:
                resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                st.session_state[cache_key] = _parse_safe_json(resp.text)
            except Exception as err:
                st.error(f"Could not generate diagnosis: {err}")

    data = st.session_state.get(cache_key)
    if data:
        st.error(f"**Why '{chosen_txt}' Was Incorrect:**\n\n{data.get('why_wrong', '')}")
        st.success("**3 Targeted Practice Questions (Same Concept, New Values):**")
        for i, pq in enumerate(data.get("similar_questions", []), start=1):
            st.markdown(f"**Practice Q{i}:** {pq.get('question_text', '')}")
            pick = st.radio("Select Answer:", pq.get("options", []), index=None, key=f"{cache_key}_pq_{i}")
            if pick is not None:
                c_i = pq.get("correct_option_index", 0)
                if pq.get("options", []).index(pick) == c_i:
                    st.success(f"Correct! Hint/Concept: {pq.get('short_hint', '')}")
                else:
                    st.warning(f"Try again! Correct answer is **{pq.get('options', [''])[c_i]}**. Hint: {pq.get('short_hint', '')}")

def render_3d_lab_tab(api_key: str, selected_language: str):
    st.subheader("🧊 Interactive 3D Physics & Vector Concept Lab")
    sim_choice = st.selectbox(
        "Choose 3D Simulation Model:",
        [
            "3D Projectile Motion & Cross-Field Deflection",
            "3D Lorentz Force (v x B) Helical Trajectory",
            "3D Torque & Angular Momentum (r x F)",
        ],
        key="sim_3d_model",
