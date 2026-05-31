/**
 * neurolyn/frontend/static/js/speech.js
 * =======================================
 * Member 4 — Speech page JS (Effa)
 *
 * Responsibilities:
 *  1. Handle file upload + drag-drop
 *  2. Handle in-browser mic recording (MediaRecorder)
 *  3. POST to /predict/speech
 *  4. Render result on page without N/A mismatches
 *  5. Save result to sessionStorage['m4_result'] and auto-redirect to results dashboard
 */

/* ── State ─────────────────────────────────────────────────────────────── */
const state = {
  audioBlob:     null,
  mediaRecorder: null,
  recChunks:     [],
  recSeconds:    0,
  recTimer:      null,
};

/* ── File chosen ────────────────────────────────────────────────────────── */
function onFileChosen(input) {
  if (!input.files.length) return;
  state.audioBlob = null;                  // clear any recorded blob
  const name = input.files[0].name;
  document.getElementById("fileChosen").classList.remove("d-none");
  document.getElementById("fileChosenName").textContent = name;
}

/* ── Drag-and-drop ──────────────────────────────────────────────────────── */
const zone = document.getElementById("uploadZone");
if (zone) {
  zone.addEventListener("dragover", e => {
    e.preventDefault();
    zone.classList.add("border-primary", "bg-light");
  });
  zone.addEventListener("dragleave", () => {
    zone.classList.remove("border-primary", "bg-light");
  });
  zone.addEventListener("drop", e => {
    e.preventDefault();
    zone.classList.remove("border-primary", "bg-light");
    const dt = e.dataTransfer;
    if (dt.files.length) {
      document.getElementById("audioFile").files = dt.files;
      onFileChosen(document.getElementById("audioFile"));
    }
  });
}

/* ── Recording ──────────────────────────────────────────────────────────── */
async function toggleRecording() {
  const btn      = document.getElementById("recordBtn");
  const icon     = document.getElementById("recordIcon");
  const txt      = document.getElementById("recordBtnTxt");
  const timerEl  = document.getElementById("recTimer");

  if (!state.mediaRecorder) {
    // ── Start ────────────────────────────────────────────────────────────
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      state.recChunks  = [];
      state.recSeconds = 0;
      state.mediaRecorder = new MediaRecorder(stream);

      state.mediaRecorder.ondataavailable = e => {
        if (e.data.size > 0) state.recChunks.push(e.data);
      };
      state.mediaRecorder.onstop = () => {
        state.audioBlob = new Blob(state.recChunks, { type: "audio/webm" });
        document.getElementById("fileChosen").classList.remove("d-none");
        document.getElementById("fileChosenName").textContent =
          `Recorded audio (${fmt(state.recSeconds)})`;
      };

      state.mediaRecorder.start();
      state.recTimer = setInterval(() => {
        state.recSeconds++;
        timerEl.textContent = fmt(state.recSeconds);
      }, 1000);

      btn.classList.replace("btn-danger", "btn-warning");
      icon.className = "bi bi-stop-circle me-1";
      txt.textContent = "Stop Recording";
    } catch {
      alert("Microphone access denied. Please allow microphone access and try again.");
    }
  } else {
    // ── Stop ─────────────────────────────────────────────────────────────
    state.mediaRecorder.stop();
    state.mediaRecorder.stream.getTracks().forEach(t => t.stop());
    state.mediaRecorder = null;
    clearInterval(state.recTimer);

    btn.classList.replace("btn-warning", "btn-danger");
    icon.className = "bi bi-record-circle me-1";
    txt.textContent = "Start Recording";
  }
}

function fmt(s) {
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
}

/* ── Analyse Speech ─────────────────────────────────────────────────────── */
async function analyseSpeech() {
  const fileInput = document.getElementById("audioFile");
  let blob        = state.audioBlob;
  let filename    = "recording.webm";

  if (!blob && fileInput.files.length) {
    blob     = fileInput.files[0];
    filename = blob.name;
  }

  if (!blob) {
    alert("Please upload an audio file or record audio first.");
    return;
  }

  /* Show spinner */
  const btn = document.getElementById("analyseBtn");
  document.getElementById("analyseTxt").textContent     = "Analysing…";
  document.getElementById("analyseSpinner").classList.remove("d-none");
  btn.disabled = true;

  try {
    const fd = new FormData();
    fd.append("audio", blob, filename);

    const res  = await fetch("/predict/speech", { method: "POST", body: fd });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Speech API error");

    /* ── Save to sessionStorage for results.js ─────────────────────────── */
    sessionStorage.setItem("m4_result", JSON.stringify(data));

    /* Set default mock data for other members so the fusion page doesn't crash if they haven't run yet */
    if (!sessionStorage.getItem("m1_result")) sessionStorage.setItem("m1_result", JSON.stringify({ score: 73.2, risk: "HIGH" }));
    if (!sessionStorage.getItem("m2_result")) sessionStorage.setItem("m2_result", JSON.stringify({ score: 85.1, risk: "HIGH" }));
    if (!sessionStorage.getItem("m3_result")) sessionStorage.setItem("m3_result", JSON.stringify({ score: 42.0, risk: "MEDIUM" }));
    sessionStorage.setItem("patient_id", "SSUET-2026-M4");

    /* ── Render on page ────────────────────────────────────────────────── */
    renderResult(data);

    /* ── 🚀 AUTO-REDIRECT TO PORTAL DASHBOARD ── */
    setTimeout(() => {
        window.location.href = "/results";
    }, 1500);

  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    document.getElementById("analyseTxt").textContent = "Analyse Speech";
    document.getElementById("analyseSpinner").classList.add("d-none");
    btn.disabled = false;
  }
}

/* ── Render result ──────────────────────────────────────────────────────── */
function renderResult(data) {
  const score = data.score;                  // 0-100
  const risk  = data.risk;                   // LOW / MEDIUM / HIGH
  const extra = data.extra || {};

  /* Score + bar */
  document.getElementById("scoreDisplay").textContent = score + "%";
  setTimeout(() => {
    document.getElementById("scoreBar").style.width = score + "%";
  }, 50);
  document.getElementById("scoreBar").className =
    "progress-bar " +
    (risk === "HIGH" ? "bg-danger" : risk === "MEDIUM" ? "bg-warning" : "bg-success");

  /* Risk badge */
  const badge = document.getElementById("riskBadge");
  badge.textContent = risk;
  badge.className   = "badge " +
    (risk === "HIGH" ? "bg-danger" : risk === "MEDIUM" ? "bg-warning text-dark" : "bg-success");

  /* Feature tiles — Fully bound to extra backend structure */
  document.getElementById("pitchVal").textContent =
    data.pitch ? data.pitch + " Hz" : "N/A";

  document.getElementById("echoVal").textContent =
    extra.echolalia_detected ? "Detected ⚠" : "Not Detected ✓";
  document.getElementById("echoVal").style.color =
    extra.echolalia_detected ? "#dc3545" : "#198754";

  document.getElementById("rateVal").textContent =
    extra.speech_rate_syllables_per_sec
      ? extra.speech_rate_syllables_per_sec + " syl/s"
      : "N/A";

  document.getElementById("pauseVal").textContent =
    extra.long_pauses_count != null ? extra.long_pauses_count + " Pauses" : "N/A";

  /* Transcript */
  document.getElementById("transcriptBox").textContent =
    data.transcript || "(no speech detected)";

  /* Show card */
  document.getElementById("resultCard").classList.remove("d-none");
}