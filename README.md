# AutoGLM Based Phone Automation

A small scaffold to interpret natural-language phone automation tasks (via an AutoGLM-style service) and dispatch them to Android agents for execution.

Overview
- Backend: Flask app interprets tasks (via autoglm_client) and manages task lifecycle and device registration.
- Web UI: Single-file UI to submit tasks and view devices/tasks.
- Android agent: Minimal Activity that registers a device, polls for tasks, executes simple actions, and reports results.

Main files (logical layout)
- backend/app.py                 — Flask backend (API endpoints, SQLite persistence)
- backend/autoglm_client.py     — Wrapper around AutoGLM-like API with a lightweight fallback parser
- backend/requirements.txt      — Python dependencies (Flask, Flask-SQLAlchemy, requests, SQLAlchemy)
- web/index.html                — Single-page web UI for submitting tasks and viewing devices/tasks
- android/.../DeviceAgentActivity.kt — Minimal Android agent that polls and executes interpreted steps

API (provided by backend/app.py)
- POST  /api/register_device            — body: {"device_id": "...", "info": {...}} (device_id optional)
- GET   /api/devices                    — list registered devices
- POST  /api/submit_task                — body: {"text": "...", "device_id": "optional"} → creates task and returns interpretation
- GET   /api/tasks                      — list recent tasks
- GET   /api/device/<device_id>/poll    — device polls for pending/assigned task
- POST  /api/task/<task_id>/report      — device reports status/result; body: {"status":"running|completed|failed", "result": {...}}
- GET   /api/task/<task_id>             — fetch single task

Environment and config
- AUTOGLM_API_KEY  — (optional) API key for remote AutoGLM service. If not set, autoglm_client falls back to a simple heuristic parser.
- AUTOGLM_ENDPOINT — (optional) Override for the AutoGLM API endpoint. Default: https://api.autoglm.example/v1/interpret
- Database: SQLite file created next to backend app (default path used by app.py).

Quick start (development)

1. Backend
   - Create and activate virtualenv:
     - Windows:
       - python -m venv venv
       - venv\Scripts\activate
   - Install dependencies:
     - pip install -r backend/requirements.txt
   - (Optional) Set AutoGLM vars:
     - AUTOGLM_API_KEY — set your key if you have a compatible service
     - AUTOGLM_ENDPOINT — set custom endpoint if needed
   - Run backend:
     - python backend/app.py
   - Default: backend listens on http://0.0.0.0:5000

2. Web UI
   - Open web/index.html in a browser (or serve it via a static server).
   - Point the "Backend URL" input to your backend (default http://localhost:5000) and use the UI to submit tasks / view devices and tasks.

3. Android agent
   - Import the `android` folder into Android Studio (or add the DeviceAgentActivity into your app).
   - Default emulator backend address in DeviceAgentActivity.kt is `http://10.0.2.2:5000` (emulator → host machine). Change if your backend runs elsewhere.
   - Build and run on emulator/device. The Activity registers the device and can start/stop polling for tasks.
   - Note: agent executes a limited, best-effort set of actions (open URLs, attempt to launch apps, copy text to clipboard, simulated screenshots). It avoids Accessibility/UiAutomator; more device-side capabilities require additional setup and permissions.

Notes & limitations
- autoglm_client attempts to call a structured-JSON AutoGLM endpoint. If the call fails or no API key is provided, a small heuristic fallback parser returns a best-effort sequence of actions.
- The Android agent is intentionally simple and uses best-effort mechanisms (intents, clipboard, saving a simulated screenshot). For robust automation you will need proper device automation tooling and permissions.
- This repository is a scaffold to demonstrate separation of concerns: backend for orchestration & interpretation, and device agent for execution and reporting.

Troubleshooting
- If tasks never appear on the device: ensure the device is registered and the backend URL in the agent matches the running backend.
- If interpretation is poor and you have an AutoGLM-compatible service, set AUTOGLM_API_KEY and (optionally) AUTOGLM_ENDPOINT.
