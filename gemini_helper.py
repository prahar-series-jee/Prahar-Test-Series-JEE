import re
import json
import streamlit as st
from google import genai
from google.genai import types

def ask_gemini(api_key: str, prompt: str, json_mode: bool = False, extra_parts: list = None):
    clean_key = str(api_key).strip().strip('"').strip("'")
    if not clean_key:
        st.error("GEMINI_API_KEY is missing in Streamlit Cloud Secrets.")
        return list() if json_mode else ""

    contents = [prompt] + (extra_parts if extra_parts else list())
    cfg = types.GenerateContentConfig(response_mime_type="application/json") if json_mode else None
    last_err = ""

    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite"):
        try:
            with genai.Client(api_key=clean_key) as client:
                resp = client.models.generate_content(model=model_name, contents=contents, config=cfg)
                raw = resp.text or ""
                if not json_mode:
                    return raw
                cleaned = raw.strip().replace("```json", "").replace("```", "").strip()
                cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
                return json.loads(cleaned)
        except Exception as err:
            last_err = f"{type(err).__name__}: {getattr(err, 'code', '')} {getattr(err, 'message', str(err))}"
            continue

    st.error(f"Gemini API Notice: {last_err}")
    return list() if json_mode else ""
