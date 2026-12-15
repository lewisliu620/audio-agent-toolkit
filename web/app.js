/* aatk Web UI — vanilla JS, no build step. */

const state = {
  file: null,
  probe: null,
  peaks: [],
  duration: 0,
  selection: null, // {start, end} seconds
  dragStartX: null,
};

const $ = (id) => document.getElementById(id);

const dropzone = $("dropzone");
const fileInput = $("file-input");

dropzone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) loadFile(fileInput.files[0]);
});
["dragover", "dragenter"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  })
);
["dragleave", "drop"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
  })
);
dropzone.addEventListener("drop", (e) => {
  const f = e.dataTransfer.files[0];
  if (f) loadFile(f);
});

async function callApi(path, formData) {
  const res = await fetch(path, { method: "POST", body: formData });
  const json = await res.json();
  if (!res.ok || !json.ok) {
    const msg = json.error ? `${json.error.type}: ${json.error.message}` : "Request failed";
    throw new Error(msg);
  }
  return json;
}

async function loadFile(file) {
  state.file = file;
  state.selection = null;
  $("drop-label").textContent = file.name;
  $("result-card").hidden = true;

  const form = new FormData();
  form.append("file", file);

  try {
    const probe = await callApi("/api/probe", form);
    state.probe = probe.data;
    state.duration = probe.data.audio.duration_s || 0;
    renderProbe(probe.data);

    const wave = await callApi("/api/waveform", form);
    state.peaks = wave.data.peaks;
    drawWaveform();

    $("meta-card").hidden = false;
    $("wave-card").hidden = false;
    $("btn-trim").disabled = false;
    $("btn-normalize").disabled = false;
  } catch (err) {
    alert(err.message);
  }
}

function renderProbe(data) {
  const a = data.audio || {};
  const l = data.loudness || {};
  const rows = [
    ["Format", a.format_name],
    ["Codec", a.codec_name],
    ["Sample rate", a.sample_rate ? `${a.sample_rate} Hz` : "—"],
    ["Channels", a.channels ?? "—"],
    ["Duration", a.duration_s ? `${a.duration_s.toFixed(3)} s` : "—"],
    ["Integrated loudness", l.integrated_lufs != null ? `${l.integrated_lufs.toFixed(1)} LUFS` : "n/a"],
    ["Mean volume", l.mean_dbfs != null ? `${l.mean_dbfs.toFixed(1)} dBFS` : "n/a"],
    ["Max volume", l.max_dbfs != null ? `${l.max_dbfs.toFixed(1)} dBFS` : "n/a"],
  ];
  $("meta-table").innerHTML = rows
    .map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)
    .join("");
}

const canvas = $("wave");
const ctx = canvas.getContext("2d");

function drawWaveform(previewX = null) {
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  if (!state.peaks.length) return;

  const barW = w / state.peaks.length;
  state.peaks.forEach((p, i) => {
    const barH = Math.max(2, p * (h - 16));
    ctx.fillStyle = "#4A90E2";
    ctx.fillRect(i * barW, (h - barH) / 2, Math.max(1, barW - 1), barH);
  });

  if (state.selection) {
    const x0 = (state.selection.start / state.duration) * w;
    const x1 = (state.selection.end / state.duration) * w;
    ctx.fillStyle = "rgba(74,144,226,0.18)";
    ctx.fillRect(x0, 0, x1 - x0, h);
  }
  if (previewX != null && state.dragStartX != null) {
    ctx.fillStyle = "rgba(74,144,226,0.10)";
    ctx.fillRect(Math.min(state.dragStartX, previewX), 0,
      Math.abs(previewX - state.dragStartX), h);
  }
}

function xToTime(x) {
  return Math.min(state.duration, Math.max(0, (x / canvas.width) * state.duration));
}

canvas.addEventListener("mousedown", (e) => {
  state.dragStartX = e.offsetX;
});
canvas.addEventListener("mousemove", (e) => {
  if (state.dragStartX == null) return;
  drawWaveform(e.offsetX);
});
canvas.addEventListener("mouseup", (e) => {
  const x0 = state.dragStartX;
  const x1 = e.offsetX;
  state.dragStartX = null;
  if (Math.abs(x1 - x0) < 3) {
    state.selection = null;
  } else {
    const t0 = xToTime(Math.min(x0, x1));
    const t1 = xToTime(Math.max(x0, x1));
    state.selection = { start: t0, end: t1 };
  }
  drawWaveform();
  $("selection-label").textContent = state.selection
    ? `selection: ${state.selection.start.toFixed(2)}s – ${state.selection.end.toFixed(2)}s`
    : "no selection";
  $("btn-trim").disabled = !state.selection;
});

$("btn-trim").addEventListener("click", async () => {
  if (!state.file || !state.selection) return;
  const form = new FormData();
  form.append("file", state.file);
  form.append("start", state.selection.start.toFixed(3));
  form.append("end", state.selection.end.toFixed(3));
  try {
    const res = await callApi("/api/trim", form);
    renderResult("Trimmed audio", res);
  } catch (err) { alert(err.message); }
});

$("btn-normalize").addEventListener("click", async () => {
  if (!state.file) return;
  const form = new FormData();
  form.append("file", state.file);
  form.append("target_lufs", "-16");
  try {
    const res = await callApi("/api/normalize", form);
    renderResult("Normalized audio", res);
  } catch (err) { alert(err.message); }
});

function renderResult(title, res) {
  const data = res.data || {};
  const artifacts = res.artifacts || data.artifacts || [];
  const links = artifacts
    .map((a) => a.download_url
      ? `<div><a href="${a.download_url}" download>${PathName(a.path)}</a>
           <span class="hint"> — ${a.detail || ""}</span></div>`
      : "")
    .join("");
  const extra = data.output && data.output.duration_s
    ? `<div>Output duration: ${data.output.duration_s.toFixed(3)}s</div>`
    : "";
  const loud = data.after
    ? `<div>Loudness: ${data.before.integrated_lufs?.toFixed(1)} → ${data.after.integrated_lufs?.toFixed(1)} LUFS</div>`
    : "";
  $("result-body").innerHTML = `<h3>${title}</h3>${extra}${loud}${links}`;
  $("result-card").hidden = false;
}

function PathName(p) {
  return String(p).split("/").pop() || "download";
}
