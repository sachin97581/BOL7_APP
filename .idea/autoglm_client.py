# python
"""
File: backend/autoglm_client.py
Simple wrapper around AutoGLM. Reads AUTOGLM_API_KEY from environment.
Sends a request asking for a JSON-formatted plan of steps.
If the network/API call fails, falls back to a small heuristic parser.
"""
import os
import requests
import json
import time

AUTOGLM_KEY = os.environ.get("AUTOGLM_API_KEY")

AUTOGLM_ENDPOINT = os.environ.get("AUTOGLM_ENDPOINT", "https://api.autoglm.example/v1/interpret")

def _fallback_parse(text):
    # Very small heuristic to produce actionable steps
    lower = text.lower()
    steps = []
    if "youtube" in lower or "play" in lower and "song" in lower:
        # open youtube and search
        steps.append({"type": "open_url", "url": "https://www.youtube.com/results?search_query=pop+song"})
        steps.append({"type": "play_first_youtube_result"})
    if "chrome" in lower or "search" in lower or "weather" in lower:
        if "weather" in lower:
            if "delhi" in lower:
                query = "weather delhi"
            else:
                query = "weather"
            steps.append({"type": "open_url", "url": f"https://www.google.com/search?q={requests.utils.quote(query)}"})
        else:
            steps.append({"type": "open_url", "url": f"https://www.google.com/search?q={requests.utils.quote(text)}"})
    if "calculator" in lower or "type 123" in lower or "type 1234" in lower:
        steps.append({"type": "open_app", "package": "com.android.calculator2"})
        steps.append({"type": "input_text", "text": "123"})
    if "screenshot" in lower:
        steps.append({"type": "screenshot"})
    if not steps:
        # generic: open google search
        steps.append({"type": "open_url", "url": f"https://www.google.com/search?q={requests.utils.quote(text)}"})
    return {"source": "fallback", "steps": steps}

def interpret_task(text):
    if not AUTOGLM_KEY:
        # no key configured; fallback
        return _fallback_parse(text)
    payload = {
        "input": text,
        "format": "json_actions",  # instruct model to return structured actions
        "max_steps": 10,
        "timestamp": int(time.time())
    }
    headers = {"Authorization": f"Bearer {AUTOGLM_KEY}", "Content-Type": "application/json"}
    try:
        resp = requests.post(AUTOGLM_ENDPOINT, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        # expect the model to return {"actions": [...]}
        actions = data.get("actions") or data.get("steps")
        if not actions:
            return _fallback_parse(text)
        return {"source": "autoglm", "steps": actions, "raw": data}
    except Exception as e:
        # log and fallback
        return _fallback_parse(text)