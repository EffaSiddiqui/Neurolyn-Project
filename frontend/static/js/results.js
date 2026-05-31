/**
 * neurolyn/frontend/static/js/results.js
 * =========================================
 * Member 4 — Results page JS
 *
 * Reads scores from sessionStorage (each member's page saves their result there),
 * calls /final_fusion, and renders the full results dashboard.
 *
 * sessionStorage keys (agreed with all members):
 *   m1_result  → { module:1, score:73.2, risk:"HIGH",   shap_chart:"base64..." }
 *   m2_result  → { module:2, score:85.1, risk:"HIGH",   gradcam:"base64...", emotions:{} }
 *   m3_result  → { module:3, score:42.0, risk:"MEDIUM", ear:0.3, eye_image:"base64..." }
 *   m4_result  → { module:4, score:61.5, risk:"MEDIUM", transcript:"...", pitch:120.5 }
 *
 * /final_fusion input:  { m1:73.2, m2:85.1, m3:42.0, m4:61.5 }
 * /final_fusion output: { final_score:66.8, severity:"Moderate", action:"Consult specialist" }
 */

/* ── Read sessionStorage ────────────────────────────────────────────────── */
function loadModuleResult(key) {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

const m1 = loadModuleResult("m1_result");
const m2 = loadModuleResult("m2_result");
const m3 = loadModuleResult("m3_result");
const m4 = loadModuleResult("m4_result");

/* ── Module display config ──────────────────────────────────────────────── */
const MODULE_CONFIG = [
  {
    key: "m1", label: "Questionnaire / XGBoost", owner: "Member 1",
    color: "#6366f1", icon: "bi-list-check", weight: "25%", data: m1,
  },
  {
    key: "m2", label: "Facial Expression / CNN", owner: "Member 2",
    color: "#ec4899", icon: "bi-emoji-smile", weight: "30%", data: m2,
  },
  {
    key: "m3", label: "Eye Tracking / MediaPipe", owner: "Member 3",
    color: "#f97316", icon: "bi-eye", weight: "25%", data: m3,
  },
  {
    key: "m4", label: "Speech AI / Whisper", owner: "Member 4",
    color: "#00b4d8", icon: "bi-mic-fill", weight: "20%", data: m4,
  },
];

/* ── On page load ────────────────────────────────────────────────────────── */
document.addEventListener("DOMContentLoaded", async () => {
  renderModuleCards();

  const scores = {
    m1: m1?.score ?? 0,
    m2: m2?.score ?? 0,
    m3: m3?.score ?? 0,
    m4: m4?.score ?? 0,
  };

  try {
    await runFusion(scores);
  } catch (err) {
    document.getElementById("fusionError").textContent =
      "Fusion error: " + err.message;
    document.getElementById("fusionError").classList.remove("d-none");
  }
});

/* ── Render individual module cards ─────────────────────────────────────── */
function renderModuleCards() {
  const container = document.getElementById("moduleCards");
  if (!container) return;

  container.innerHTML = MODULE_CONFIG.map(mod => {
    const score = mod.data?.score ?? null;
    const risk  = mod.data?.risk  ?? "PENDING";
    const pct   = score != null ? score : 0;
    const riskClass = risk === "HIGH"   ? "danger"
                    : risk === "MEDIUM" ? "warning"
                    : risk === "LOW"    ? "success"
                    : "secondary";

    // Extra detail per module type
    let detail = "";
    if (mod.key === "m4" && mod.data) {
      detail = `
        <div class="small text-muted mt-2">
          Pitch: <strong>${mod.data.pitch ?? "N/A"} Hz</strong> &nbsp;
          Transcript: <em>${(mod.data.transcript || "").substring(0, 60)}…</em>
        </div>`;
    } else if (mod.key === "m3" && mod.data) {
      detail = `<div class="small text-muted mt-2">EAR: <strong>${mod.data.ear ?? "N/A"}</strong></div>`;
    } else if (mod.key === "m2" && mod.data?.gradcam) {
      detail = `<img src="data:image/png;base64,${mod.data.gradcam}"
                     class="img-fluid rounded mt-2" alt="Grad-CAM" style="max-height:80px"/>`;
    } else if (mod.key === "m1" && mod.data?.shap_chart) {
      detail = `<img src="data:image/png;base64,${mod.data.shap_chart}"
                     class="img-fluid rounded mt-2" alt="SHAP" style="max-height:80px"/>`;
    }

    return `
      <div class="col-sm-6 col-lg-3">
        <div class="card h-100 shadow-sm" style="border-top:4px solid ${mod.color}">
          <div class="card-body">
            <div class="d-flex justify-content-between align-items-start mb-2">
              <div>
                <div class="small text-muted fw-semibold text-uppercase" style="letter-spacing:.8px">
                  ${mod.owner}
                </div>
                <div class="fw-semibold" style="font-size:.9rem">${mod.label}</div>
              </div>
              <i class="bi ${mod.icon} fs-4" style="color:${mod.color}"></i>
            </div>

            <div class="display-6 fw-bold mb-1" style="color:${mod.color}">
              ${score != null ? score + "%" : "—"}
            </div>

            <div class="progress mb-2" style="height:6px">
              <div class="progress-bar"
                   style="width:${pct}%;background:${mod.color};transition:width 1s ease">
              </div>
            </div>

            <div class="d-flex justify-content-between align-items-center">
              <span class="badge bg-${riskClass} ${riskClass === 'warning' ? 'text-dark' : ''}">
                ${risk}
              </span>
              <small class="text-muted">Weight: ${mod.weight}</small>
            </div>

            ${detail}
          </div>
        </div>
      </div>`;
  }).join("");

  /* Animate bars after paint */
  setTimeout(() => {
    document.querySelectorAll(".progress-bar").forEach(b => {
      const w = b.style.width; b.style.width = "0%";
      setTimeout(() => { b.style.width = w; }, 50);
    });
  }, 100);
}

/* ── Call /final_fusion and render result ───────────────────────────────── */
async function runFusion(scores) {
  const res  = await fetch("/final_fusion", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(scores),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Fusion failed");

  renderFusion(data, scores);

  /* Store for PDF download */
  window._fusionPayload = {
    ...data,
    scores,
    patient_id:    sessionStorage.getItem("patient_id") || "ANON-001",
    speech_detail: m4 || null,
  };
}

/* ── Render fusion result ───────────────────────────────────────────────── */
function renderFusion(data, scores) {
  const panel = document.getElementById("fusionPanel");
  if (!panel) return;

  const sev       = data.severity;
  const sevColor  = sev === "Severe" ? "#dc3545"
                  : sev === "Moderate" ? "#fd7e14"
                  : "#198754";

  panel.innerHTML = `
    <div class="card shadow border-0" style="background:#0f1f3d;color:#fff;border-radius:14px">
      <div class="card-body p-4">
        <div class="row align-items-center">

          <div class="col-md-6 mb-3 mb-md-0">
            <div class="text-white-50 small text-uppercase fw-semibold mb-1" style="letter-spacing:1.2px">
              Final ASD Screening Score
            </div>
            <div class="display-4 fw-bold">${data.final_score}%</div>
            <div class="text-white-50 small mt-1">Weighted across 4 analytical modules</div>
          </div>

          <div class="col-md-3 text-center mb-3 mb-md-0">
            <div class="text-white-50 small mb-2">Severity</div>
            <span class="badge fs-5 px-4 py-2 rounded-pill"
                  style="background:${sevColor}">${sev}</span>
          </div>

          <div class="col-md-3">
            <div class="text-white-50 small mb-2">Recommended Action</div>
            <div class="fw-semibold" style="font-size:.95rem">${data.action}</div>
          </div>

        </div>

        <!-- Formula -->
        <hr class="border-secondary mt-3 mb-3">
        <div class="small text-white-50 mb-1 fw-semibold">Fusion Formula</div>
        <div class="d-flex flex-wrap gap-2 align-items-center" style="font-family:monospace;font-size:.82rem">
          <span class="badge bg-secondary">${scores.m1} × 25%</span>
          <span>+</span>
          <span class="badge bg-secondary">${scores.m2} × 30%</span>
          <span>+</span>
          <span class="badge bg-secondary">${scores.m3} × 25%</span>
          <span>+</span>
          <span class="badge bg-secondary">${scores.m4} × 20%</span>
          <span>=</span>
          <span class="badge" style="background:${sevColor}">${data.final_score}%</span>
        </div>

      </div>
    </div>

    <!-- PDF download -->
    <div class="mt-3">
      <button class="btn btn-success" onclick="downloadPDF()">
        <i class="bi bi-file-earmark-pdf-fill me-2"></i>Download PDF Report
      </button>
      <small class="text-muted ms-3">
        Full clinical report with module breakdown and medical disclaimer.
      </small>
    </div>`;
}

/* ── Download PDF ───────────────────────────────────────────────────────── */
async function downloadPDF() {
  if (!window._fusionPayload) {
    alert("Run the screening first.");
    return;
  }
  try {
    const res = await fetch("/report/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(window._fusionPayload),
    });
    if (!res.ok) throw new Error("PDF generation failed");
    const blob = await res.blob();
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement("a");
    a.href     = url;
    a.download = `Neurolyn_Report_${window._fusionPayload.patient_id}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    alert("PDF error: " + err.message);
  }
}
