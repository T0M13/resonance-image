const state = {
  status: null,
  style: "auto",
  imageData: null,
  imageName: null,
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

function renderStatus(data) {
  state.status = data;
  const comfy = data.comfy || {};
  const status = $("comfyStatus");
  status.textContent = comfy.up ? "ComfyUI Ready" : "ComfyUI Offline";
  status.className = `status-pill ${comfy.up ? "ok" : "bad"}`;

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

function jobTitle(job) {
  return job.prompt.length > 96 ? `${job.prompt.slice(0, 96)}...` : job.prompt;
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
    node.querySelector(".meta").textContent =
      `${job.checkpoint || "model"} | ${job.width}x${job.height} | seed ${job.seed}`;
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
  };
  if (seed) payload.seed = Number(seed);
  if (state.imageData) {
    payload.mode = "img2img";
    payload.image_data = state.imageData;
    payload.image_name = state.imageName || "source.png";
    payload.denoise = Number($("denoise").value || 0.75);
  }
  return payload;
}

async function generate() {
  const payload = currentPayload();
  if (!payload.prompt) {
    setMessage("Prompt is required.", true);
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

function setupUpload() {
  $("sourceImage").addEventListener("change", (event) => {
    const file = event.target.files?.[0];
    const preview = $("uploadPreview");
    preview.innerHTML = "";
    state.imageData = null;
    state.imageName = null;
    if (!file) {
      preview.classList.add("hidden");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      state.imageData = String(reader.result);
      state.imageName = file.name;
      const img = document.createElement("img");
      img.src = state.imageData;
      preview.appendChild(img);
      preview.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  });
}

function setupActions() {
  $("generateBtn").addEventListener("click", generate);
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
  setupUpload();
  await loadStatus();
  await loadGallery();
  setInterval(loadStatus, 10000);
}

init();
