"""
neurolyn/models/speech_ai/predictor.py
=======================================
All audio intelligence lives here — imported by api/speech_routes.py.
Keeps the route file clean and the ML code testable in isolation.
"""

from __future__ import annotations

import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import librosa
import whisper


# ── Whisper model (lazy singleton) ─────────────────────────────────────────

_model: whisper.Whisper | None = None


def _get_model() -> whisper.Whisper:
    global _model
    if _model is None:
        # "base" is fast; swap to "small" for better accuracy on noisy audio
        _model = whisper.load_model("base")
    return _model


ALLOWED_EXTENSIONS = {"wav", "mp3", "ogg", "flac", "m4a", "webm"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ── 1. Transcription ────────────────────────────────────────────────────────

def transcribe(filepath: str) -> dict[str, Any]:
    """Run Whisper on an audio file and return transcript + metadata."""
    result = _get_model().transcribe(filepath, fp16=False)
    return {
        "text":     result.get("text", "").strip(),
        "language": result.get("language", "unknown"),
    }


# ── 2. Echolalia detection ──────────────────────────────────────────────────

def detect_echolalia(text: str) -> dict[str, Any]:
    """
    Two-signal echolalia detector:
      a) Consecutive n-gram repetition  (immediate echolalia)
      b) Single content-word dominance  (>30 % of tokens → delayed echolalia)
    """
    if not text:
        return {"detected": False, "redundancy_score": 0.0, "repeated_phrases": []}

    cleaned = re.sub(r"[^\w\s]", "", text.lower())
    words = cleaned.split()

    # Signal A — immediate phrase repetition
    immediate: list[str] = []
    for n in range(2, 6):
        grams = [" ".join(words[i:i + n]) for i in range(len(words) - n)]
        for i in range(len(grams) - 1):
            if grams[i] == grams[i + 1]:
                immediate.append(grams[i])

    # Signal B — lexical redundancy
    stopwords = {
        "the", "a", "an", "and", "or", "but", "is", "are", "was", "were",
        "i", "you", "he", "she", "it", "we", "they", "my", "your",
        "this", "that", "to", "of", "in", "on", "at", "for", "with",
    }
    content = [w for w in words if w not in stopwords]
    if content:
        most_common_freq = Counter(content).most_common(1)[0][1]
        redundancy = most_common_freq / len(words)
    else:
        redundancy = 0.0

    detected = bool(immediate) or redundancy > 0.30

    return {
        "detected":         detected,
        "redundancy_score": round(float(redundancy), 4),
        "repeated_phrases": list(set(immediate))[:10],
    }


# ── 3. Acoustic feature extraction ─────────────────────────────────────────

def extract_acoustics(filepath: str) -> dict[str, Any]:
    """
    Librosa-based feature extraction:
      - Pitch mean (F0) via pyin
      - Monotonicity index (low pitch variance = near-monotone)
      - Speech rate (syllable proxy from RMS peaks)
      - Pause analysis (silent gaps > 250 ms)
    Returns features dict + an acoustic_risk float [0, 1].
    """
    y, sr = librosa.load(filepath, sr=16000, mono=True)
    duration = librosa.get_duration(y=y, sr=sr)

    # Pitch
    f0, voiced_flag, _ = librosa.pyin(
        y,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=sr,
    )
    valid_f0 = f0[voiced_flag] if voiced_flag is not None else np.array([])
    valid_f0 = valid_f0[~np.isnan(valid_f0)] if len(valid_f0) else np.array([])

    if len(valid_f0) > 1:
        pitch_mean = float(np.mean(valid_f0))
        pitch_std  = float(np.std(valid_f0))
        pitch_cv   = pitch_std / (pitch_mean + 1e-6)
        monotonicity = float(max(0.0, 1.0 - pitch_cv / 0.35))
    else:
        pitch_mean = pitch_std = pitch_cv = 0.0
        monotonicity = 0.5

    # Speech rate
    rms = librosa.feature.rms(y=y)[0]
    voiced_frames  = np.sum(rms > rms.mean() * 0.6)
    frame_dur      = librosa.frames_to_time(1, sr=sr)
    speech_rate    = (voiced_frames * frame_dur * 3.5) / max(duration, 1.0)
    rate_risk      = 0.7 if (speech_rate < 2.0 or speech_rate > 8.0) else \
                     0.4 if (speech_rate < 3.0 or speech_rate > 7.0) else 0.1

    # Pauses
    intervals = librosa.effects.split(y, top_db=30)
    pauses = []
    for i in range(1, len(intervals)):
        gap = (intervals[i][0] - intervals[i - 1][1]) / sr
        if gap > 0.25:
            pauses.append(gap)
    long_pauses = sum(1 for p in pauses if p > 2.0)
    mean_pause  = float(np.mean(pauses)) if pauses else 0.0
    pause_risk  = min(1.0, long_pauses * 0.3 + mean_pause * 0.1)

    acoustic_risk = float(np.clip(
        monotonicity * 0.35 + rate_risk * 0.35 + pause_risk * 0.30,
        0.0, 1.0,
    ))

    return {
        "duration_seconds":             round(duration, 2),
        "pitch_mean_hz":                round(pitch_mean, 2),
        "pitch_std_hz":                 round(pitch_std, 2),
        "monotonicity_index":           round(monotonicity, 4),
        "speech_rate_syllables_per_sec": round(float(speech_rate), 2),
        "num_pauses":                   len(pauses),
        "mean_pause_duration_sec":      round(mean_pause, 4),
        "long_pauses_count":            long_pauses,
        "acoustic_risk":                round(acoustic_risk, 4),
    }


# ── 4. Composite speech score ───────────────────────────────────────────────

def compute_speech_score(
    echolalia: dict[str, Any],
    acoustics: dict[str, Any],
) -> float:
    """
    Weighted blend → 0–1 score:
      acoustic_risk  55 %
      echolalia flag 30 %
      redundancy     15 %
    """
    score = (
        acoustics["acoustic_risk"] * 0.55
        + (1.0 if echolalia["detected"] else 0.0) * 0.30
        + echolalia["redundancy_score"] * 0.15
    )
    return round(float(np.clip(score, 0.0, 1.0)), 4)


# ── 5. Risk label ───────────────────────────────────────────────────────────

def score_to_risk(score: float) -> str:
    if score < 0.40:
        return "LOW"
    elif score < 0.70:
        return "MEDIUM"
    return "HIGH"


# ── 6. Full pipeline (called by route) ─────────────────────────────────────

def run_speech_pipeline(filepath: str) -> dict[str, Any]:
    """
    Runs the full pipeline and returns the agreed JSON contract:
    {
      "module": 4,
      "score": float (0–100),
      "risk": "LOW" | "MEDIUM" | "HIGH",
      "transcript": str,
      "pitch": float
    }
    Plus an 'extra' key with detailed sub-features (not shown on results page
    but available for the PDF report generator / fusion engine).
    """
    transcription = transcribe(filepath)
    echolalia     = detect_echolalia(transcription["text"])
    acoustics     = extract_acoustics(filepath)
    raw_score     = compute_speech_score(echolalia, acoustics)

    # Convert 0-1 to 0-100 to match the agreed format from the screenshot
    score_100 = round(raw_score * 100, 1)

    return {
        # ── AGREED contract fields ──────────────────────────────────────
        "module":     4,
        "score":      score_100,
        "risk":       score_to_risk(raw_score),
        "transcript": transcription["text"],
        "pitch":      acoustics["pitch_mean_hz"],
        # ── Extra detail (used by fusion / PDF) ─────────────────────────
        "extra": {
            "language":          transcription["language"],
            "echolalia_detected": echolalia["detected"],
            "redundancy_score":  echolalia["redundancy_score"],
            "repeated_phrases":  echolalia["repeated_phrases"],
            **acoustics,
        },
    }
