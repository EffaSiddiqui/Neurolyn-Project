"""
neurolyn/api/fusion_routes.py
==============================
Member 4 — Fusion Engine + PDF Report Blueprint

Routes:
  POST /final_fusion    ← collects all 4 module scores, returns final result
  POST /report/pdf      ← generates downloadable clinical PDF

Agreed input (from frontend results.js):
{
  "m1": 73.2,    ← score 0-100 from Member 1
  "m2": 85.1,    ← score 0-100 from Member 2
  "m3": 42.0,    ← score 0-100 from Member 3
  "m4": 61.5     ← score 0-100 from Member 4 (speech)
}

Agreed output (fusion_routes → results.js):
{
  "final_score": 66.8,
  "severity":    "Moderate",
  "action":      "Consult specialist"
}
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from flask import Blueprint, jsonify, request, send_file

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    BaseDocTemplate, Frame, HRFlowable,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

fusion_bp = Blueprint("fusion", __name__)

# ── Weights (as specified) ──────────────────────────────────────────────────
#  Final = (M1 × 0.25) + (M2 × 0.30) + (M3 × 0.25) + (M4 × 0.20)
WEIGHTS = {"m1": 0.25, "m2": 0.30, "m3": 0.25, "m4": 0.20}


# ─────────────────────────────────────────────────────────────────────────────
# Pure logic helpers
# ─────────────────────────────────────────────────────────────────────────────

def compute_final_score(scores: dict[str, float]) -> float:
    """Weighted average. Scores must be on 0-100 scale."""
    return round(
        sum(scores[k] * w for k, w in WEIGHTS.items()),
        1,
    )


def score_to_severity(score: float) -> str:
    """Map 0-100 fusion score to severity tier."""
    if score < 40:
        return "Mild"
    elif score < 70:
        return "Moderate"
    return "Severe"


def severity_to_action(severity: str) -> str:
    return {
        "Mild":     "Monitor and re-screen in 6 months",
        "Moderate": "Consult specialist",
        "Severe":   "Immediate clinical referral required",
    }.get(severity, "Consult specialist")


MEDICAL_DISCLAIMER = (
    "IMPORTANT MEDICAL DISCLAIMER: This system is a screening support tool "
    "only, not a definitive medical diagnosis. Results must be reviewed by a "
    "qualified clinician and must NOT be used as the sole basis for any "
    "clinical decision, diagnosis, or treatment plan."
)

MODULE_LABELS = {
    "m1": ("Questionnaire / XGBoost",   "Member 1"),
    "m2": ("Facial Expression / CNN",   "Member 2"),
    "m3": ("Eye Tracking / MediaPipe",  "Member 3"),
    "m4": ("Speech AI / Whisper",       "Member 4"),
}


# ─────────────────────────────────────────────────────────────────────────────
# PDF generator
# ─────────────────────────────────────────────────────────────────────────────

def _page_decor(canvas, doc):
    """Header + footer on every page."""
    canvas.saveState()
    w, h = A4
    # Header
    canvas.setFillColor(colors.HexColor("#0f1f3d"))
    canvas.rect(0, h - 2.0 * cm, w, 2.0 * cm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(1.5 * cm, h - 1.3 * cm, "Neurolyn — ASD Screening Report")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w - 1.5 * cm, h - 1.3 * cm,
                           datetime.now().strftime("%d %b %Y  %H:%M"))
    # Footer
    canvas.setFillColor(colors.HexColor("#0f1f3d"))
    canvas.rect(0, 0, w, 1.1 * cm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawCentredString(w / 2, 0.35 * cm,
                             f"CONFIDENTIAL — For Clinical Use Only  |  Page {doc.page}")
    canvas.restoreState()


def generate_pdf(data: dict[str, Any]) -> bytes:
    """Build and return a PDF as bytes."""
    buf = io.BytesIO()
    doc = BaseDocTemplate(
        buf, pagesize=A4,
        topMargin=2.6 * cm, bottomMargin=1.7 * cm,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)
    doc.addPageTemplates([PageTemplate(frames=[frame], onPage=_page_decor)])

    NAVY  = colors.HexColor("#0f1f3d")
    MID   = colors.HexColor("#1a3a6b")
    ACNT  = colors.HexColor("#00c2e0")

    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17,
                         textColor=NAVY, spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12,
                         textColor=MID, spaceBefore=14, spaceAfter=4)
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=13)
    disc = ParagraphStyle("disc", fontName="Helvetica-Oblique", fontSize=8,
                           leading=11, textColor=colors.HexColor("#7f1d1d"),
                           backColor=colors.HexColor("#fff3f3"),
                           borderColor=colors.HexColor("#e74c3c"),
                           borderWidth=1, borderPadding=6,
                           alignment=TA_JUSTIFY)

    story: list = []
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph("ASD Screening Report", h1))
    story.append(HRFlowable(width="100%", thickness=2, color=ACNT, spaceAfter=6))

    # Session info
    pid = data.get("patient_id", "ANON-001")
    info = [["Patient ID", pid, "Date", datetime.now().strftime("%d %B %Y")]]
    it = Table(info, colWidths=[3.5 * cm, 6 * cm, 2.5 * cm, 6 * cm])
    it.setStyle(TableStyle([
        ("FONTNAME",  (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",  (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE",  (0, 0), (-1, -1), 8),
        ("BACKGROUND",(0, 0), (-1, -1), colors.HexColor("#f0f4ff")),
        ("BOX",       (0, 0), (-1, -1), 0.5, colors.HexColor("#ccc")),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#ddd")),
        ("TOPPADDING",(0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
    ]))
    story.append(it)
    story.append(Spacer(1, 0.4 * cm))

    # Disclaimer
    story.append(Paragraph("⚠  " + MEDICAL_DISCLAIMER, disc))
    story.append(Spacer(1, 0.4 * cm))

    # Fusion result
    story.append(Paragraph("Fusion Score Summary", h2))
    fs   = data.get("final_score", 0)
    sev  = data.get("severity", "N/A")
    act  = data.get("action", "N/A")
    sev_color = {"Mild": "#10b981", "Moderate": "#f59e0b", "Severe": "#ef4444"}.get(sev, "#888")

    summary = [
        ["Final Score", "Severity", "Recommended Action"],
        [f"{fs}%", sev, act],
    ]
    st = Table(summary, colWidths=[5 * cm, 5 * cm, 8 * cm])
    st.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 10),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("BACKGROUND",    (0, 1), (-1, 1), colors.HexColor("#f7f9ff")),
        ("TEXTCOLOR",     (1, 1), (1, 1), colors.HexColor(sev_color)),
        ("FONTNAME",      (0, 1), (-1, 1), "Helvetica-Bold"),
        ("BOX",           (0, 0), (-1, -1), 1, MID),
        ("INNERGRID",     (0, 0), (-1, -1), 0.4, colors.HexColor("#bbb")),
    ]))
    story.append(st)
    story.append(Spacer(1, 0.4 * cm))

    # Module breakdown
    story.append(Paragraph("Module Score Breakdown", h2))
    scores = data.get("scores", {})
    rows = [["Module", "Owner", "Raw Score (0-100)", "Weight", "Contribution"]]
    for key, (label, owner) in MODULE_LABELS.items():
        raw = scores.get(key, 0)
        w   = WEIGHTS[key]
        rows.append([label, owner, f"{raw}", f"{int(w*100)}%", f"{raw * w:.1f}"])
    rows.append(["TOTAL", "", "", "", f"{fs}%"])

    mt = Table(rows, colWidths=[5.5 * cm, 3.5 * cm, 3.5 * cm, 2 * cm, 3.5 * cm])
    mt.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), MID),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ("ALIGN",         (2, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS",(0, 1), (-1, -2), [colors.white, colors.HexColor("#f0f4ff")]),
        ("BACKGROUND",    (0, -1), (-1, -1), NAVY),
        ("TEXTCOLOR",     (0, -1), (-1, -1), colors.white),
        ("FONTNAME",      (0, -1), (-1, -1), "Helvetica-Bold"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BOX",           (0, 0), (-1, -1), 0.8, MID),
        ("INNERGRID",     (0, 0), (-1, -1), 0.3, colors.HexColor("#ccc")),
    ]))
    story.append(mt)
    story.append(Spacer(1, 0.4 * cm))

    # Speech detail
    speech = data.get("speech_detail", {})
    if speech:
        story.append(Paragraph("Speech Module Detail", h2))
        extra = speech.get("extra", {})
        sd = [
            ["Feature", "Value"],
            ["Transcript", (speech.get("transcript", "") or "")[:120] + "…"],
            ["Pitch (Hz)",  str(speech.get("pitch", "N/A"))],
            ["Echolalia Detected", "YES" if extra.get("echolalia_detected") else "NO"],
            ["Redundancy Score",   str(extra.get("redundancy_score", "N/A"))],
            ["Monotonicity Index", str(extra.get("monotonicity_index", "N/A"))],
            ["Speech Rate (syl/s)",str(extra.get("speech_rate_syllables_per_sec", "N/A"))],
            ["Long Pauses",        str(extra.get("long_pauses_count", "N/A"))],
        ]
        sdt = Table(sd, colWidths=[6 * cm, 12 * cm])
        sdt.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), MID),
            ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4ff")]),
            ("BOX",           (0, 0), (-1, -1), 0.6, MID),
            ("INNERGRID",     (0, 0), (-1, -1), 0.3, colors.HexColor("#ccc")),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(sdt)
        story.append(Spacer(1, 0.3 * cm))

    # Explainability placeholders
    story.append(Paragraph("Explainability Visualisations (Pending Integration)", h2))
    ph = [
        ["Visualisation",               "Module",   "Status"],
        ["SHAP Feature Importance",     "Member 1", "Pending"],
        ["Grad-CAM Facial Heatmap",     "Member 2", "Pending"],
        ["Gaze Fixation Map",           "Member 3", "Pending"],
        ["Pitch Contour / MFCC",        "Member 4", "Available"],
    ]
    pht = Table(ph, colWidths=[8 * cm, 4 * cm, 6 * cm])
    pht.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), colors.HexColor("#555")),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.HexColor("#fafafa"), colors.HexColor("#f0f0f0")]),
        ("TEXTCOLOR",     (2, -1), (2, -1), colors.HexColor("#059669")),
        ("FONTNAME",      (2, -1), (2, -1), "Helvetica-Bold"),
        ("BOX",           (0, 0), (-1, -1), 0.6, colors.HexColor("#aaa")),
        ("INNERGRID",     (0, 0), (-1, -1), 0.3, colors.HexColor("#ccc")),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(pht)
    story.append(Spacer(1, 0.4 * cm))

    # Repeat disclaimer
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#ccc"), spaceAfter=4))
    story.append(Paragraph("⚠  " + MEDICAL_DISCLAIMER, disc))

    doc.build(story)
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@fusion_bp.route("/final_fusion", methods=["POST"])
def final_fusion():
    """
    POST /final_fusion
    ------------------
    Input JSON (agreed contract):
    { "m1": 73.2, "m2": 85.1, "m3": 42.0, "m4": 61.5 }

    Returns (agreed contract):
    { "final_score": 66.8, "severity": "Moderate", "action": "Consult specialist" }
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    missing = [k for k in ("m1", "m2", "m3", "m4") if k not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {missing}"}), 400

    try:
        scores = {k: float(data[k]) for k in ("m1", "m2", "m3", "m4")}
    except (TypeError, ValueError) as e:
        return jsonify({"error": f"Scores must be numeric: {e}"}), 400

    for k, v in scores.items():
        if not (0.0 <= v <= 100.0):
            return jsonify({"error": f"{k} must be 0–100, got {v}"}), 400

    final_score = compute_final_score(scores)
    severity    = score_to_severity(final_score)
    action      = severity_to_action(severity)

    return jsonify({
        "final_score": final_score,
        "severity":    severity,
        "action":      action,
        # Extra context for the frontend results page
        "scores":      scores,
        "weights":     WEIGHTS,
    }), 200


@fusion_bp.route("/report/pdf", methods=["POST"])
def report_pdf():
    """
    POST /report/pdf
    ----------------
    Accepts the full fusion payload (same as /final_fusion plus optional
    patient_id and speech_detail).
    Returns a downloadable PDF.
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    try:
        pdf_bytes = generate_pdf(data)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    pid      = data.get("patient_id", "ANON")
    filename = f"Neurolyn_Report_{pid}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
