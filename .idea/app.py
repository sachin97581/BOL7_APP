# python
"""
File: backend/app.py
Flask backend main application.
Runs on port 5000.

Endpoints:
- POST /api/register_device
- GET  /api/devices
- POST /api/submit_task
- GET  /api/tasks
- GET  /api/device/<device_id>/poll
- POST /api/task/<task_id>/report
- GET  /api/task/<task_id>

Uses SQLAlchemy SQLite for persistence and autoglm_client.interpret_task.
"""
import os
import uuid
import json
import datetime
from flask import Flask, request, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from autoglm_client import interpret_task

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data.db")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# Models
class Device(db.Model):
    id = db.Column(db.String, primary_key=True)
    info = db.Column(db.Text)  # JSON
    last_seen = db.Column(db.DateTime, default=func.now())

class Task(db.Model):
    id = db.Column(db.String, primary_key=True)
    text = db.Column(db.Text)
    interpretation = db.Column(db.Text)  # JSON
    assigned_device = db.Column(db.String, db.ForeignKey("device.id"), nullable=True)
    status = db.Column(db.String, default="pending")  # pending, assigned, running, completed, failed, timed_out
    created_at = db.Column(db.DateTime, default=func.now())
    updated_at = db.Column(db.DateTime, default=func.now(), onupdate=func.now())
    result = db.Column(db.Text)  # JSON

with app.app_context():
    db.create_all()

# Helpers
def device_json(device):
    return {
        "id": device.id,
        "info": json.loads(device.info or "{}"),
        "last_seen": device.last_seen.isoformat() if device.last_seen else None
    }

def task_json(task):
    return {
        "id": task.id,
        "text": task.text,
        "interpretation": json.loads(task.interpretation or "null") if task.interpretation else None,
        "assigned_device": task.assigned_device,
        "status": task.status,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "result": json.loads(task.result or "null") if task.result else None
    }

# Device registration
@app.route("/api/register_device", methods=["POST"])
def register_device():
    payload = request.get_json(force=True)
    device_id = payload.get("device_id") or str(uuid.uuid4())
    info = payload.get("info", {})
    device = Device.query.get(device_id)
    if device:
        device.info = json.dumps(info)
        device.last_seen = datetime.datetime.utcnow()
    else:
        device = Device(id=device_id, info=json.dumps(info))
        db.session.add(device)
    db.session.commit()
    return jsonify({"device_id": device_id}), 201

# List devices
@app.route("/api/devices", methods=["GET"])
def list_devices():
    devices = Device.query.all()
    return jsonify([device_json(d) for d in devices])

# Submit task
@app.route("/api/submit_task", methods=["POST"])
def submit_task():
    payload = request.get_json(force=True)
    text = payload.get("text")
    if not text:
        abort(400, "text is required")
    target_device = payload.get("device_id")  # optional
    # Interpret with AutoGLM (may raise or return fallback)
    try:
        interpretation = interpret_task(text)
    except Exception as e:
        interpretation = {"error": "autoglm_failed", "message": str(e)}
    task_id = str(uuid.uuid4())
    task = Task(id=task_id, text=text, interpretation=json.dumps(interpretation),
                assigned_device=target_device, status="pending")
    db.session.add(task)
    db.session.commit()
    return jsonify({"task_id": task_id, "interpretation": interpretation}), 201

# List tasks
@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    tasks = Task.query.order_by(Task.created_at.desc()).all()
    return jsonify([task_json(t) for t in tasks])

# Device polling for pending work
@app.route("/api/device/<device_id>/poll", methods=["GET"])
def poll_device(device_id):
    device = Device.query.get(device_id)
    if not device:
        abort(404, "device not registered")
    device.last_seen = datetime.datetime.utcnow()
    db.session.commit()
    # Find pending task assigned to this device first
    task = Task.query.filter_by(status="pending", assigned_device=device_id).order_by(Task.created_at).first()
    if not task:
        # find unassigned pending task and assign
        task = Task.query.filter_by(status="pending", assigned_device=None).order_by(Task.created_at).first()
        if task:
            task.assigned_device = device_id
            task.status = "assigned"
            db.session.commit()
    if not task:
        return jsonify({"task": None})
    # Return the interpretation and task metadata
    return jsonify({"task": task_json(task)})

# Device reports execution result
@app.route("/api/task/<task_id>/report", methods=["POST"])
def report_task(task_id):
    payload = request.get_json(force=True)
    status = payload.get("status")
    result = payload.get("result", {})
    task = Task.query.get(task_id)
    if not task:
        abort(404, "task not found")
    if status not in ("running", "completed", "failed"):
        abort(400, "invalid status")
    task.status = status
    task.result = json.dumps(result)
    db.session.commit()
    return jsonify({"ok": True})

# Get single task
@app.route("/api/task/<task_id>", methods=["GET"])
def get_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        abort(404)
    return jsonify(task_json(task))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)