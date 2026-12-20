import re
import json
import urllib.request

def ask_gemini(api_key: str, prompt: str, json_mode: bool = False, extra_parts: list = None):
    url = f"https://googleapis.com{api_key}"
    parts = [{"text": prompt}]
    if extra_parts:
        parts.extend(extra_parts)
    body = {"contents": [{"parts": parts}]}
    if json_mode:
        body["generationConfig"] = {"responseMimeType": "application/json"}

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        if not json_mode:
            return text
        cleaned = text.strip().replace("```json", "").replace("```", "").strip()
        cleaned = re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', cleaned)
        return json.loads(cleaned)
