---
name: prism-dev
description: Work on the Prism local ComfyUI wrapper. Use when modifying the prompt-first web UI, ComfyUI workflow builders, launch scripts, model strategy, docs, or server behavior for this project.
---

# Prism Dev

Read these first:

1. `docs/handoff.md`
2. `docs/architecture.md`
3. `docs/model-strategy.md`

Keep the project lightweight:

- Prefer Python standard library and static HTML/CSS/JS.
- Do not add npm, React, FastAPI, or other runtime dependencies unless the requested feature clearly needs them.
- Do not commit model weights, generated images, logs, or ComfyUI itself.
- Keep workflows compatible with stock ComfyUI nodes unless working on an explicit optional pack.

Current backend surface:

- Modes flow through `POST /api/generate` with `mode` = `txt2img` | `img2img` | `merge`.
- `POST /api/upscale` upscales an existing output image 4x by re-uploading its bytes.
- `GET /api/status` returns installed models, styles, defaults, plus `auth` and `retention`.
- Workflow builders live in `workflows.py`: `build_txt2img_workflow`,
  `build_img2img_workflow`, `build_merge_workflow`, `build_upscale_workflow`.
  Each supports LoRA stacking via `_add_loras`.

Server mode (`--server` / `PRISM_SERVER=1`) adds auth + retention:

- `prism/auth.py` — stdlib scrypt users, cookie sessions, single-use invite codes.
  JSON stores under `data/` (git-ignored). Keep this module dependency-free.
- `prism/retention.py` — `run_cleanup(state, ttl_hours)` + background thread; deletes
  images + job records past the TTL. Never delete outside `data/comfy-*`.
- Auth gating is centralized in `Handler.gate()` and the open-route lists in
  `route_get` / `route_post`. Static auth pages: `login.html`, `setup.html`, `admin.html`.
- Local desktop launch keeps auth + cleanup OFF; only server mode enables them.
- UI theme is the amber/gold "ink" palette in `static/styles.css` (mirrors the Resonance
  audio app). Keep new UI consistent with `.glass`, gradient `.primary`, and chips.

When adding generation capabilities:

- Add workflow construction in `prism/workflows.py` (stock nodes only unless it is an explicit optional pack).
- Add model detection or preset metadata in `prism/model_registry.py`.
- Add prompt parsing only when it belongs in the prompt language (`prompt_magic.py`).
- Keep the UI controls compact and responsive; the frontend is plain `static/app.js` (no framework).
- Uploaded images go to the ComfyUI input root; reference them by the name the upload returns.
- Validate by building workflow JSON in tests before trying a real generation.

When touching launchers:

- Windows entrypoint is `start.ps1`; `.cmd` only delegates to it.
- Linux entrypoint is `start.sh`.
- Preserve `PRISM_*` environment variable overrides.
- Prefer hidden background app starts on Windows.

Before handoff:

- Run `python -m unittest discover -s tests`.
- Run `python scripts/doctor.py` when ComfyUI is available.
- Update `docs/handoff.md` with new limitations and next work.
