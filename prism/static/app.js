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
};

const $ = (id) => document.getElementById(id);

const examples = [
  "A heroic fox knight character, full body concept art, emerald cloak, readable game silhouette --ar 2:3",
  "A cozy alpine village at sunrise, cinematic landscape, snow mist, warm window lights --ar 16:9",
  "A set of 16 fantasy potion icons, clean 2D game asset sheet, readable at small size --ar 1:1",
  "A tiny robot gardener sprite sheet, 8 directional walk cycle, clean grid, pixel-art friendly --ar 3:2",
  "A realistic studio photo of a glass perfume bottle shaped like a crescent moon, premium product lighting",
  "A cartoon spaceship diner with cute alien staff, polished animation background --ar 16:9",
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
  $("generateBtn").textContent = value ? "Creating" : "Create";
}

function renderUser(auth) {
  const menu = $("userMenu");
  if (!auth || !auth.enabled || !auth.user) {
    menu.classList.add("hidden");
    return;
  }
  menu.classList.remove("hidden");
  $("userName").textContent = auth.user;
  $("userDot").textContent = (auth.user[0] || "?").toUpperCase();
  $("adminLink").classList.toggle("hidden", auth.role !== "admin");
}

function renderStatus(data) {
  state.status = data;
  const comfy = data.comfy || {};
  const status = $("comfyStatus");
  status.textContent = comfy.up ? "ComfyUI Ready" : "ComfyUI Offline";
  status.className = `status-pill ${comfy.up ? "ok" : "bad"}`;

  renderUser(data.auth);

  const modelCount = Object.values(data.models || {}).reduce((sum, list) => sum + list.length, 0);
  $("runtimeLine").textContent = comfy.path
    ? `${modelCount} models found at ${comfy.path}`
    : `${modelCount} models found`;

  const checkpoint = $("checkpoint");
  const selected = checkpoint.value;
  checkpoint.innerHTML = "";
  const checkpoints = data.models?.checkpoints || [];
  for (const model of checkpoints) {
    const opt = document.createElement("option");
    opt.value = model.name;
    opt.textContent = `${model.name} (${model.size_mb} MB)`;
    checkpoint.appendChild(opt);
  }
  checkpoint.value = selected || data.default_checkpoint || checkpoints[0]?.name || "";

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
  if (state.mode === "img2img" && $("denoise").value === "0.55") $("denoise").value = "0.75";
  if (isMerge) $("denoise").value = "0.55";
}

function jobTitle(job) {
  return job.prompt.length > 96 ? `${job.prompt.slice(0, 96)}...` : job.prompt;
}

function jobMeta(job) {
  if (job.mode === "upscale") return `${job.checkpoint || "upscaler"} · upscaled`;
  const size = job.width && job.height ? `${job.width}x${job.height}` : "";
  const parts = [job.checkpoint || "model", size, job.seed != null ? `seed ${job.seed}` : ""];
  return parts.filter(Boolean).join(" | ");
}

function renderGallery(jobs) {
  const gallery = $("gallery");
  gallery.innerHTML = "";
  if (!jobs.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "No images yet";
    gallery.appendChild(empty);
    return;
  }

  const template = $("jobTemplate");
  for (const job of jobs) {
    const node = template.content.firstElementChild.cloneNode(true);
    node.id = `job-${job.id}`;
    node.querySelector("h2").textContent = jobTitle(job);
    node.querySelector(".meta").textContent = jobMeta(job);
    const status = node.querySelector(".job-status");
    status.textContent = job.status || "queued";
    status.classList.add(job.status || "queued");

    const images = node.querySelector(".images");
    if (job.images?.length) {
      for (const image of job.images) {
        const link = document.createElement("a");
        link.className = "image-link";
        link.href = image.url;
        link.download = image.filename;
        link.target = "_blank";
        const img = document.createElement("img");
        img.src = image.url;
        img.alt = job.prompt;
        link.appendChild(img);
        images.appendChild(link);
      }
    } else {
      const pending = document.createElement("div");
      pending.className = "pending-box";
      pending.textContent = job.error || (job.status === "failed" ? "Failed" : "Rendering");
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

    node.querySelector("pre").textContent = JSON.stringify(job, null, 2);
    gallery.appendChild(node);

    if (!["done", "failed", "error"].includes(job.status)) {
      pollJob(job.id);
    }
  }
}

async function loadStatus() {
  try {
    const data = await requestJson("/api/status");
    renderStatus(data);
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
      await new Promise((resolve) => setTimeout(resolve, 1800));
      const data = await requestJson(`/api/jobs/${id}`);
      const job = data.job;
      const card = $(`job-${id}`);
      if (card) {
        await loadGallery();
      }
      if (["done", "failed", "error"].includes(job.status)) break;
    }
  } catch (error) {
    setMessage(error.message, true);
  } finally {
    state.polling.delete(id);
    setBusy(false);
  }
}

function currentPayload() {
  const seed = $("seed").value.trim();
  const payload = {
    prompt: $("prompt").value.trim(),
    style: state.style,
    quality: $("quality").value,
    checkpoint: $("checkpoint").value,
    width: Number($("width").value),
    height: Number($("height").value),
    negative: $("negative").value.trim(),
    mode: state.mode,
    loras: [...state.loras],
  };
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
  if (!payload.prompt) {
    setMessage("Prompt is required.", true);
    return;
  }
  if ((state.mode === "img2img" || state.mode === "merge") && !state.imageData) {
    setMessage("This mode needs a source image.", true);
    return;
  }
  if (state.mode === "merge" && !state.imageDataB) {
    setMessage("Merge mode needs a second image.", true);
    return;
  }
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
  bindUpload("sourceImage", "uploadPreview", (data, name) => {
    state.imageData = data;
    state.imageName = name;
  });
  bindUpload("sourceImageB", "uploadPreviewB", (data, name) => {
    state.imageDataB = data;
    state.imageNameB = name;
  });
}

function setupUserMenu() {
  const chip = $("userChip");
  const dropdown = $("userDropdown");
  if (!chip) return;
  chip.addEventListener("click", (e) => {
    e.stopPropagation();
    dropdown.classList.toggle("hidden");
  });
  document.addEventListener("click", () => dropdown.classList.add("hidden"));
  $("logoutBtn").addEventListener("click", async () => {
    try {
      await fetch("/api/auth", { method: "DELETE" });
    } catch (e) {}
    location.replace("/login");
  });
}

function setupActions() {
  $("generateBtn").addEventListener("click", generate);
  $("mode").addEventListener("change", updateMode);
  $("randomBtn").addEventListener("click", () => {
    $("prompt").value = examples[Math.floor(Math.random() * examples.length)];
  });
  $("refreshBtn").addEventListener("click", async () => {
    try {
      const data = await requestJson("/api/refresh-models", { method: "POST" });
      renderStatus(data);
      setMessage("Models refreshed.");
    } catch (error) {
      setMessage(error.message, true);
    }
  });
}

async function init() {
  setupActions();
  setupUploads();
  setupUserMenu();
  updateMode();
  await loadStatus();
  await loadGallery();
  setInterval(loadStatus, 10000);
}

init();
