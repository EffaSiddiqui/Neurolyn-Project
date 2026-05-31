"""
neurolyn/app.py
===============
Main Flask entry point — Member 4 (Effa) owns this file.
Registers every team member's Blueprint so Flask auto-routes everything.
"""

import os
import pydub
from flask import Flask, jsonify, render_template
from flask_cors import CORS
from config import config

# ── FFmpeg Automatic Path Unblocker ─────────────────────────────────────────
try:
    import ffdl
    ffmpeg_dir = os.path.join(os.path.expanduser("~"), ".ffdl", "bin")
    if os.path.exists(ffmpeg_dir):
        if ffmpeg_dir not in os.environ["PATH"]:
            os.environ["PATH"] += os.path.pathsep + ffmpeg_dir
        pydub.AudioSegment.converter = os.path.join(ffmpeg_dir, "ffmpeg.exe")
        pydub.AudioSegment.ffprobe = os.path.join(ffmpeg_dir, "ffprobe.exe")
        print("🚀 FFmpeg successfully linked from:", ffmpeg_dir)
except Exception as e:
    print("⚠️ FFmpeg dynamic link note:", e)


# ── Member 4 Blueprints (Aapka part) ────────────────────────────────────────
from api.speech_routes import speech_bp
from api.fusion_routes import fusion_bp

# ── Other members' blueprints ──
# from api.questionnaire_routes import questionnaire_bp   # Member 1
# from api.face_routes import face_bp                     # Member 2
# from api.eye_routes import eye_bp                       # Member 3

app = Flask(
    __name__,
    template_folder="frontend/templates",
    static_folder="frontend/static",
)

# Load development configurations from config.py
app.config.from_object(config["development"])
CORS(app)

# ── Register Blueprints ─────────────────────────────────────────────────────
app.register_blueprint(speech_bp)
app.register_blueprint(fusion_bp)


# ── Frontend Pages Routing ──────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def home_page():
    return render_template("index.html")


@app.route("/speech", methods=["GET"])
def speech_page():
    return render_template("speech.html")


@app.route("/results", methods=["GET"])
def results_page():
    return render_template("result.html")


# ── API Discovery Discovery Endpoint ────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "name": "Neurolyn ASD Core Pipeline",
        "status": "running",
        "version": "1.0.0",
        "endpoints": {
            "speech": "/predict/speech",
            "fusion": "/final_fusion",
            "report": "/report/pdf"
        }
    }), 200


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)