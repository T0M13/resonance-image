const state = {
  status: null,
  style: "auto",
  mode: "txt2img",
  imageData: null,
  imageName: null,
  imageDataB: null,
  imageNameB: null,
  loras: new Set(),
  polling: new Set(),
  deleted: new Set(),
  auth: null,
  sizeTouched: false,
  checkpointTouched: false,
  lightboxZoom: 1,
};

const $ = (id) => document.getElementById(id);

const examples = [
  "A heroic fox knight character, full body concept art, emerald cloak, readable game silhouette --ar 2:3 --style character",
  "A cozy alpine village at sunrise, cinematic landscape, snow mist, warm window lights --ar 16:9 --style landscape",
  "A set of 16 fantasy potion icons, clean 2D game asset sheet, readable at small size --ar 1:1 --style icon",
  "A tiny robot gardener sprite sheet, 8 directional walk cycle, clean grid, pixel-art friendly --ar 3:2 --style sprite_sheet",
  "A realistic studio photo of a glass perfume bottle shaped like a crescent moon, premium product lighting --style photoreal",
  "A cartoon spaceship diner with cute alien staff, polished animation background --ar 16:9 --style cartoon",
];

async function requestJson(url, options = {}) {
  const res = await fetch(url, options);
  if (res.status === 401) {
    location.replace("/login");
    throw new Error("Not signed in");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  return data;
}

function setMessage(text, error = false) {
  const node = $("message");
  node.textContent = text || "";
  node.classList.toggle("error", error);
}

function setBusy(value) {
  $("generateBtn").disabled = value;
  $("generateBtn").textContent = value ? "Generating..." : "Generate image";
}

/* ---------------- status + user ---------------- */
function renderUser(auth) {
  state.auth = auth || {};
  const isAdmin = state.auth.role === "admin";
  $("adminBtn").classList.toggle("hidden", !isAdmin);
  const signedIn = state.auth.enabled && state.auth.user;
  $("userName").classList.toggle("hidden", !signedIn);
  $("logoutBtn").classList.toggle("hidden", !signedIn);
  if (signedIn) $("userName").textContent = state.auth.user;
  const hint = $("adminHint");
  if (hint) {
    hint.textContent = state.auth.enabled
      ? ""
      : "Local mode - accounts are off. Invite codes take effect when you run server mode.";
  }
}

function renderStatus(data) {
  state.status = data;
  const up = data.comfy && data.comfy.up;
  const dot = $("statusDot");
  dot.className = `status-dot ${up ? "ok" : "bad"}`;
  dot.title = up ? "ComfyUI ready" : "ComfyUI offline";

  renderUser(data.auth);

  const checkpoint = $("checkpoint");
  const selected = checkpoint.value;
  checkpoint.innerHTML = "";
  const autoOpt = document.createElement("option");
  autoOpt.value = "";
  autoOpt.textContent = "Auto model";
  checkpoint.appendChild(autoOpt);
  const checkpoints = data.models?.checkpoints || [];
  for (const model of checkpoints) {
    const opt = document.createElement("option");
    opt.value = model.name;
    opt.textContent = `${model.name} (${model.size_mb} MB)`;
    checkpoint.appendChild(opt);
  }
  checkpoint.value = state.checkpointTouched ? selected : "";

  renderStyles(data.styles || {});
  renderLoras(data.models?.loras || []);
}

function renderStyles(styles) {
  const toolbar = $("styles");
  if (toolbar.children.length) return;
  for (const [id, preset] of Object.entries(styles)) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `style-btn ${id === state.style ? "active" : ""}`;
    btn.dataset.style = id;
    btn.textContent = preset.label || id;
    btn.addEventListener("click", () => selectStyle(id));
    toolbar.appendChild(btn);
  }
}

function renderLoras(loras) {
  const box = $("loras");
  box.innerHTML = "";
  if (!loras.length) {
    box.innerHTML = '<span class="muted">No LoRAs installed</span>';
    return;
  }
  for (const lora of loras) {
    const chip = document.createElement("label");
    chip.className = `lora-chip ${state.loras.has(lora.name) ? "active" : ""}`;
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = lora.name;
    input.checked = state.loras.has(lora.name);
    input.addEventListener("change", () => {
      if (input.checked) state.loras.add(lora.name);
      else state.loras.delete(lora.name);
      chip.classList.toggle("active", input.checked);
    });
    chip.appendChild(input);
    chip.appendChild(document.createTextNode(lora.name.replace(/\.(safetensors|ckpt|pt|pth)$/i, "")));
    box.appendChild(chip);
  }
}

function selectStyle(id) {
  state.style = id;
  state.sizeTouched = false;
  document.querySelectorAll(".style-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.style === id);
  });
  const preset = state.status?.styles?.[id];
  if (preset?.size) {
    $("width").value = preset.size[0];
    $("height").value = preset.size[1];
  }
}

function updateMode() {
  state.mode = $("mode").value;
  const needsImage = state.mode === "img2img" || state.mode === "merge";
  const isMerge = state.mode === "merge";
  $("imageInputs").classList.toggle("hidden", !needsImage);
  $("slotB").classList.toggle("hidden", !isMerge);
  $("blendWrap").classList.toggle("hidden", !isMerge);
  $("sourceLabelA").textContent = isMerge ? "First Image" : "Source Image";
  if (isMerge) $("denoise").value = "0.55";
  // opening a mode that needs an image? make sure Options is visible
  if (needsImage) openOptions(true);
}

/* ---------------- gallery ---------------- */
function jobTitle(job) {
  return job.prompt.length > 96 ? `${job.prompt.slice(0, 96)}...` : job.prompt;
}
function jobMeta(job) {
  if (job.mode === "upscale") return `${job.checkpoint || "upscaler"} | upscaled`;
  const size = job.width && job.height ? `${job.width}x${job.height}` : "";
  const style = job.style && job.style !== "auto" ? job.style.replace(/_/g, " ") : "";
  return [job.checkpoint || "model", style, size, job.seed != null ? `seed ${job.seed}` : ""].filter(Boolean).join(" | ");
}

function isFinal(job) {
  return ["done", "failed", "error"].includes(job.status);
}

function createJobNode(job) {
  const template = $("jobTemplate");
  const node = template.content.firstElementChild.cloneNode(true);
  node.id = `job-${job.id}`;
  node.querySelector("h2").textContent = jobTitle(job);
  node.querySelector(".meta").textContent = jobMeta(job);

  const status = node.querySelector(".job-status");
  status.textContent = job.status || "queued";
  status.classList.add(job.status || "queued");

  node.querySelector(".delete-btn").addEventListener("click", () => deleteJob(job));

  const images = node.querySelector(".images");
  if (job.images?.length) {
    for (const image of job.images) {
      const tile = document.createElement("div");
      tile.className = "image-tile";
      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.className = "image-open";
      openBtn.title = "Open preview";
      openBtn.addEventListener("click", () => openLightbox(job, image));
      const img = document.createElement("img");
      img.src = image.url;
      img.alt = job.prompt;
      img.loading = "lazy";
      img.decoding = "async";
      img.addEventListener("error", () => {
        const fallback = document.createElement("div");
        fallback.className = "pending-box";
        fallback.textContent = "Image unavailable";
        tile.replaceWith(fallback);
      });
      const download = document.createElement("a");
      download.className = "ghost-btn image-download";
      download.href = image.url;
      download.download = image.filename;
      download.textContent = "Download";
      openBtn.appendChild(img);
      tile.appendChild(openBtn);
      tile.appendChild(download);
      images.appendChild(tile);
    }
  } else {
    const pending = document.createElement("div");
    pending.className = "pending-box";
    pending.textContent = job.error || (job.status === "failed" ? "Failed" : "Rendering...");
    images.appendChild(pending);
  }

  const done = job.status === "done" && job.images?.length;
  const upscaleBtn = node.querySelector(".upscale-btn");
  if (done && job.mode !== "upscale") {
    upscaleBtn.classList.remove("hidden");
    upscaleBtn.addEventListener("click", () => upscaleJob(job));
  }

  const reuseBtn = node.querySelector(".reuse-btn");
  if (job.prompt && job.mode !== "upscale") {
    reuseBtn.classList.remove("hidden");
    reuseBtn.addEventListener("click", () => {
      $("prompt").value = job.prompt;
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  const folderBtn = node.querySelector(".open-folder-btn");
  if (done) {
    folderBtn.classList.remove("hidden");
    folderBtn.addEventListener("click", openOutputFolder);
  }

  const details = node.querySelector(".job-details");
  const pre = node.querySelector("pre");
  details.addEventListener("toggle", () => {
    if (details.open && !pre.textContent) pre.textContent = JSON.stringify(job, null, 2);
  }, { once: true });

  if (!isFinal(job) && !state.polling.has(job.id)) pollJob(job.id);
  return node;
}

function renderGallery(jobs) {
  const gallery = $("gallery");
  if (!jobs.length) {
    gallery.innerHTML = "";
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "No images yet - describe something and hit Generate.";
    gallery.appendChild(empty);
    return;
  }
  const fragment = document.createDocumentFragment();
  for (const job of jobs) {
    fragment.appendChild(createJobNode(job));
  }
  gallery.replaceChildren(fragment);
}

async function loadStatus() {
  try {
    renderStatus(await requestJson("/api/status"));
  } catch (error) {
    setMessage(error.message, true);
  }
}
async function loadGallery() {
  try {
    const data = await requestJson("/api/gallery");
    renderGallery(data.jobs || []);
  } catch (error) {
    setMessage(error.message, true);
  }
}

async function pollJob(id) {
  if (state.polling.has(id)) return;
  state.polling.add(id);
  try {
    for (;;) {
      await new Promise((r) => setTimeout(r, 1800));
      if (state.deleted.has(id)) break;
      const data = await requestJson(`/api/jobs/${id}`);
      const current = $(`job-${id}`);
      if (current) current.replaceWith(createJobNode(data.job));
      else await loadGallery();
      if (isFinal(data.job)) break;
    }
  } catch (error) {
    if (!state.deleted.has(id)) setMessage(error.message, true);
  } finally {
    state.polling.delete(id);
    setBusy(false);
  }
}

async function deleteJob(job) {
  if (!confirm("Delete this image and remove it from the gallery?")) return;
  state.deleted.add(job.id);
  const node = $(`job-${job.id}`);
  if (node) node.remove();
  try {
    const data = await requestJson(`/api/jobs/${job.id}`, { method: "DELETE" });
    setMessage(`Deleted ${data.removed_files || 0} file(s).`);
    await loadGallery();
  } catch (error) {
    state.deleted.delete(job.id);
    setMessage(error.message, true);
    await loadGallery();
  }
}

async function openOutputFolder() {
  try {
    await requestJson("/api/open-output-folder", { method: "POST" });
    setMessage("Opened output folder.");
  } catch (error) {
    setMessage(error.message, true);
  }
}

/* ---------------- lightbox ---------------- */
function setLightboxZoom(value) {
  state.lightboxZoom = Math.max(0.5, Math.min(4, value));
  const baseWidth = Math.min(window.innerWidth * 0.92, 1200);
  $("lightboxImage").style.width = `${Math.round(baseWidth * state.lightboxZoom)}px`;
  $("lightboxZoom").textContent = `${Math.round(state.lightboxZoom * 100)}%`;
}

function openLightbox(job, image) {
  state.lightboxZoom = 1;
  const box = $("lightbox");
  const img = $("lightboxImage");
  const download = $("lightboxDownload");
  $("lightboxTitle").textContent = jobTitle(job);
  img.src = image.url;
  img.alt = job.prompt || "Generated image";
  download.href = image.url;
  download.download = image.filename || "prism-image.png";
  box.classList.remove("hidden");
  document.body.classList.add("lightbox-open");
  setLightboxZoom(1);
  $("lightboxClose").focus();
}

function closeLightbox() {
  $("lightbox").classList.add("hidden");
  $("lightboxImage").removeAttribute("src");
  document.body.classList.remove("lightbox-open");
}

function setupLightbox() {
  $("lightboxClose").addEventListener("click", closeLightbox);
  $("lightboxReset").addEventListener("click", () => setLightboxZoom(1));
  $("lightboxZoomIn").addEventListener("click", () => setLightboxZoom(state.lightboxZoom + 0.25));
  $("lightboxZoomOut").addEventListener("click", () => setLightboxZoom(state.lightboxZoom - 0.25));
  $("lightboxStage").addEventListener("click", (event) => {
    if (event.target === $("lightboxStage")) closeLightbox();
  });
  $("lightboxStage").addEventListener("wheel", (event) => {
    if ($("lightbox").classList.contains("hidden")) return;
    event.preventDefault();
    setLightboxZoom(state.lightboxZoom + (event.deltaY < 0 ? 0.15 : -0.15));
  }, { passive: false });
  document.addEventListener("keydown", (event) => {
    if ($("lightbox").classList.contains("hidden")) return;
    if (event.key === "Escape") closeLightbox();
    if (event.key === "+" || event.key === "=") setLightboxZoom(state.lightboxZoom + 0.25);
    if (event.key === "-") setLightboxZoom(state.lightboxZoom - 0.25);
    if (event.key === "0") setLightboxZoom(1);
  });
  window.addEventListener("resize", () => {
    if (!$("lightbox").classList.contains("hidden")) setLightboxZoom(state.lightboxZoom);
  });
}

/* ---------------- generate ---------------- */
function currentPayload() {
  const seed = $("seed").value.trim();
  const payload = {
    prompt: $("prompt").value.trim(),
    style: state.style,
    quality: $("quality").value,
    negative: $("negative").value.trim(),
    mode: state.mode,
    loras: [...state.loras],
  };
  if (state.checkpointTouched && $("checkpoint").value) payload.checkpoint = $("checkpoint").value;
  if (state.sizeTouched) {
    payload.width = Number($("width").value);
    payload.height = Number($("height").value);
  }
  if (seed) payload.seed = Number(seed);
  if (state.mode === "img2img" || state.mode === "merge") {
    payload.image_data = state.imageData;
    payload.image_name = state.imageName || "source.png";
    payload.denoise = Number($("denoise").value || 0.75);
  }
  if (state.mode === "merge") {
    payload.image_data_b = state.imageDataB;
    payload.image_name_b = state.imageNameB || "source_b.png";
    payload.blend_factor = Number($("blend").value || 0.5);
  }
  return payload;
}

async function generate() {
  const payload = currentPayload();
  if (!payload.prompt) return setMessage("Describe an image first.", true);
  if ((state.mode === "img2img" || state.mode === "merge") && !state.imageData)
    return setMessage("This mode needs a source image (open Options).", true);
  if (state.mode === "merge" && !state.imageDataB)
    return setMessage("Merge needs a second image.", true);
  setBusy(true);
  setMessage("Queued.");
  try {
    const data = await requestJson("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    await loadGallery();
    pollJob(data.job.id);
  } catch (error) {
    setBusy(false);
    setMessage(error.message, true);
  }
}

async function upscaleJob(job) {
  const image = job.images?.[0];
  if (!image) return;
  setMessage("Upscaling...");
  try {
    const data = await requestJson("/api/upscale", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: image.filename, subfolder: image.subfolder, type: image.type }),
    });
    await loadGallery();
    pollJob(data.job.id);
    setMessage("Upscale queued.");
  } catch (error) {
    setMessage(error.message, true);
  }
}

function bindUpload(inputId, previewId, onLoad) {
  $(inputId).addEventListener("change", (event) => {
    const file = event.target.files?.[0];
    const preview = $(previewId);
    preview.innerHTML = "";
    if (!file) {
      preview.classList.add("hidden");
      onLoad(null, null);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result);
      onLoad(result, file.name);
      const img = document.createElement("img");
      img.src = result;
      preview.appendChild(img);
      preview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  });
}
function setupUploads() {
  bindUpload("sourceImage", "uploadPreview", (d, n) => { state.imageData = d; state.imageName = n; });
  bindUpload("sourceImageB", "uploadPreviewB", (d, n) => { state.imageDataB = d; state.imageNameB = n; });
}

/* ---------------- options / help / admin toggles ---------------- */
function openOptions(open) {
  $("options").classList.toggle("hidden", !open);
  $("optionsToggle").classList.toggle("on", open);
  $("optionsToggle").textContent = open ? "Hide options" : "Options";
}
function togglePanel(id, others) {
  const el = $(id);
  const willShow = el.classList.contains("hidden");
  others.forEach((o) => $(o).classList.add("hidden"));
  el.classList.toggle("hidden", !willShow);
  return willShow;
}

/* ---------------- admin ---------------- */
async function loadAdmin() {
  try {
    const data = await requestJson("/api/admin");
    renderInvites(data.invites || []);
    renderAdminUsers(data.users || []);
    const r = data.retention || {};
    $("retentionInfo").textContent = r.cleanup_enabled
      ? `Images and job records are deleted automatically after ${r.ttl_hours} hours.`
      : "Automatic cleanup is off (it turns on in server mode).";
  } catch (error) {
    setMessage(error.message, true);
  }
}
function renderInvites(invites) {
  const box = $("invites");
  box.innerHTML = "";
  if (!invites.length) { box.innerHTML = '<p class="muted" style="margin-top:8px">No invites yet.</p>'; return; }
  for (const inv of invites) {
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = `<span class="code">${inv.code}</span><span class="muted">${inv.used_by ? "used by " + inv.used_by : "unused"}</span>`;
    const btn = document.createElement("button");
    btn.className = "ghost-btn danger";
    btn.textContent = "Revoke";
    btn.onclick = () => adminAction({ action: "revokeInvite", code: inv.code });
    row.appendChild(btn);
    box.appendChild(row);
  }
}
function renderAdminUsers(users) {
  const box = $("users");
  box.innerHTML = "";
  if (!users.length) { box.innerHTML = '<p class="muted" style="margin-top:8px">No accounts (local mode).</p>'; return; }
  for (const u of users) {
    const row = document.createElement("div");
    row.className = "row";
    const tag = u.role === "admin" ? '<span class="tag admin">admin</span>' : '<span class="tag">user</span>';
    row.innerHTML = `<span>${u.username}${tag}</span>`;
    if (u.role !== "admin") {
      const btn = document.createElement("button");
      btn.className = "ghost-btn danger";
      btn.textContent = "Delete";
      btn.onclick = () => adminAction({ action: "deleteUser", username: u.username });
      row.appendChild(btn);
    }
    box.appendChild(row);
  }
}
async function adminAction(body) {
  try {
    await requestJson("/api/admin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    loadAdmin();
  } catch (error) {
    setMessage(error.message, true);
  }
}

/* ---------------- wiring ---------------- */
function setupActions() {
  $("generateBtn").addEventListener("click", generate);
  $("mode").addEventListener("change", updateMode);
  $("checkpoint").addEventListener("change", () => { state.checkpointTouched = true; });
  $("width").addEventListener("input", () => { state.sizeTouched = true; });
  $("height").addEventListener("input", () => { state.sizeTouched = true; });
  $("optionsToggle").addEventListener("click", () => openOptions($("options").classList.contains("hidden")));
  $("randomBtn").addEventListener("click", () => {
    $("prompt").value = examples[Math.floor(Math.random() * examples.length)];
  });
  $("prompt").addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") generate();
  });

  $("helpBtn").addEventListener("click", () => togglePanel("helpPanel", ["adminPanel"]));
  $("adminBtn").addEventListener("click", () => {
    if (togglePanel("adminPanel", ["helpPanel"])) loadAdmin();
  });
  $("logoutBtn").addEventListener("click", async () => {
    try { await fetch("/api/auth", { method: "DELETE" }); } catch (e) {}
    location.replace("/login");
  });

  $("genInvite").addEventListener("click", async () => {
    await adminAction({ action: "invite" });
  });
  $("cleanupNow").addEventListener("click", async () => {
    $("cleanupMsg").textContent = "Cleaning...";
    try {
      const data = await requestJson("/api/admin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "cleanup" }),
      });
      $("cleanupMsg").textContent = `Removed ${data.removed_jobs} job(s), ${data.removed_files} file(s).`;
    } catch (error) {
      $("cleanupMsg").textContent = error.message;
    }
  });
}

function applyHash() {
  const h = location.hash;
  if (h === "#options") openOptions(true);
  else if (h === "#help") togglePanel("helpPanel", ["adminPanel"]);
  else if (h === "#admin") { if (togglePanel("adminPanel", ["helpPanel"])) loadAdmin(); }
}

async function init() {
  setupActions();
  setupUploads();
  setupLightbox();
  updateMode();
  await loadStatus();
  await loadGallery();
  applyHash();
  window.addEventListener("hashchange", applyHash);
  setInterval(loadStatus, 10000);
}

init();
