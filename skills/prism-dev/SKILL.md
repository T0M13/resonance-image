---
name: prism-dev
description: Work on the Prism local ComfyUI wrapper. Use when modifying the prompt-first web UI, ComfyUI workflow builders, launch scripts, model strategy, docs, auth/admin flows, or server behavior for this project.
---

# Prism Dev

Read these first:

1. `docs/handoff.md`
2. `docs/architecture.md`
3. `docs/model-strategy.md`

Keep the project lightweight:

- Prefer Python standard library and static HTML/CSS/JS.
- Do not add npm, React, FastAPI, or runtime dependencies unless the requested
  feature clearly needs them.
- Do not commit model weights, generated images, logs, auth JSON, or ComfyUI itself.
- Keep workflows compatible with stock ComfyUI nodes unless working on an explicit
  optional pack.

Current UI shape:

- The main studio is a Resonance-style single centered column.
- First screen: one large prompt field, **Options** toggle, **Random idea**, and
  **Generate image** below the field.
- Options contain style chips, mode, model, quality, size, uploads, denoise,
  merge blend, negative prompt, seed, and LoRAs.
- Model and size controls are soft defaults until the user edits them. Prompt
  flags such as `--style sprite_sheet` and `--ar 3:2` must win over untouched UI
  defaults.
- Header has **How to use** and **Admin** panels. Admin is visible to admin users;
  local mode reports that accounts are off until server mode is enabled.
- Gallery images open in a lightweight lightbox with zoom controls. Downloads are
  explicit buttons/links, not the default click behavior on the image itself.
- Theme is the amber/gold "ink" palette in `prism/static/styles.css`. Keep new UI
  consistent with `.glass`, `.primary`, `.ghost-btn`, chips, and compact panels.

Current backend surface:

- Modes flow through `POST /api/generate` with `mode` = `txt2img` | `img2img` | `merge`.
- `POST /api/upscale` upscales an existing output image 4x by re-uploading its bytes.
- `DELETE /api/jobs/{id}` deletes the job record and generated files, but only
  after resolving paths under managed `data/comfy-*` directories.
- `POST /api/open-output-folder` opens `data/comfy-output` in local desktop mode;
  keep it disabled in server mode.
- `GET /api/status` returns installed models, styles, defaults, plus `auth` and `retention`.
- `prism/prompt_magic.py` parses prompt flags, infers styles, and adds style
  prompt terms. Keep this parser deterministic and covered by tests.
- `prism/model_registry.py` owns style presets and automatic checkpoint choice.
  Auto model should choose a suitable local checkpoint for the resolved style
  while explicit user/model prompt choices still win.
- Workflow builders live in `workflows.py`: `build_txt2img_workflow`,
  `build_img2img_workflow`, `build_merge_workflow`, `build_upscale_workflow`.
  Each supports LoRA stacking via `_add_loras`.

Server mode adds auth + retention:

- Enable with `start.ps1 -Server`, `./start.sh --server`, `python -m prism.server --server`,
  or `PRISM_SERVER=1`.
- `prism/auth.py`: stdlib scrypt users, cookie sessions, single-use invite codes.
  JSON stores under `data/` (git-ignored). Keep this module dependency-free.
- `prism/retention.py`: `run_cleanup(state, ttl_hours)` + background thread; deletes
  images and job records past the TTL. Never delete outside `data/comfy-*`.
- Auth gating is centralized in `Handler.gate()` and the open-route lists in
  `route_get` / `route_post`.
- Static auth/admin pages: `login.html`, `setup.html`, `admin.html`.
- Local desktop launch keeps auth + cleanup off; only server mode enables them.

When adding generation capabilities:

- Add workflow construction in `prism/workflows.py` (stock nodes only unless it is
  an explicit optional pack).
- Add model detection or preset metadata in `prism/model_registry.py`.
- Add prompt parsing only when it belongs in the prompt language (`prompt_magic.py`).
- Keep UI controls compact and responsive; the frontend is plain `static/app.js`.
- Uploaded images go to the ComfyUI input root; reference them by the name the
  upload returns.
- Validate by building workflow JSON in tests before trying a real generation.

When touching launchers:

- Windows entrypoint is `start.ps1`; `.cmd` only delegates to it.
- Linux entrypoint is `start.sh`.
- `--server` / `-Server` must be forwarded into `prism.server`; changing only the
  bind address is not enough.
- In auth mode, use `/api/auth/status` for readiness checks because `/api/status`
  is protected.
- Preserve `PRISM_*` environment variable overrides.
- Prefer hidden background app starts on Windows.

Before handoff:

- Run `python -m unittest discover -s tests`.
- Run `python scripts/doctor.py` when ComfyUI is available.
- For UI work, verify desktop and mobile screenshots when a local server can run.
- Update `docs/handoff.md` with new limitations and next work.
