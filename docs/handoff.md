# Handoff

## Current State

The repo is a working v0.3 local ComfyUI-backed image generator with optional
server mode for shared use. The backend is still Python standard library only;
the frontend is static HTML/CSS/JS.

Implemented:

- Resonance-style Prism UI: one centered prompt field first, **Options** for
  details, **Generate image** below the prompt, gallery underneath.
- Inline **How to use** and **Admin** panels in the main header.
- Standalone `/login`, `/setup`, and `/admin` pages using the same amber/gold UI.
- Three generation modes: Text -> Image, Image -> Image, Merge Two.
- LoRA picker, Upscale 4x button (`/api/upscale`), reuse-prompt shortcut.
- Gallery preview UX: clicking an image opens a lightweight zoomable lightbox;
  download is a separate per-image button.
- Gallery delete: `DELETE /api/jobs/{id}` removes the job and generated files
  only from managed `data/comfy-*` directories.
- Local **Open folder** button calls `POST /api/open-output-folder`; it is
  disabled in server mode because it would open a folder on the server host.
- Smart prompt handling in `prism/prompt_magic.py`: Midjourney-like flags such
  as `--ar`, `--style`, `--seed`, `--steps`, `--cfg`, `--negative`, `--denoise`,
  and `--lora` are parsed and stripped before ComfyUI submission. Prompt flags
  override soft UI defaults.
- Auto model selection in `prism/model_registry.py`: when the model is left on
  **Auto model**, Prism chooses a checkpoint suited to the resolved style
  (for example DreamShaper for sprite sheets/game assets and RealisticVision for
  photoreal when those files exist).
- ComfyUI auto-start, GPU/CPU auto-detect, first-run preflight in both launchers.
- Model scanning, txt2img / img2img / merge / upscale workflow builders.
- Job persistence and image proxy.
- **Server mode** (`--server`, `start.ps1 -Server`, `./start.sh --server`, or
  `PRISM_SERVER=1`):
  - Auth in `prism/auth.py`: scrypt users, 7-day cookie sessions, single-use
    invite codes.
  - Admin panel: invite generation/revocation, user list/delete, cleanup now.
  - Retention in `prism/retention.py`: background cleanup deletes images and job
    records older than `PRISM_IMAGE_TTL_HOURS` (default 24).
  - `logs/service.log` records every start/stop.
- Docs: usage, server/auth/retention, architecture, model strategy, this handoff,
  and `skills/prism-dev/SKILL.md`.

Important recent fix:

- The launchers now forward server mode into `prism.server`. Before this, `--server`
  only changed the bind address, so login/invites/cleanup did not turn on.
- `start.ps1` readiness now checks `/api/auth/status`, which is reachable before
  login. Checking `/api/status` fails in auth mode because it correctly returns 401.
- UI defaults are now intentionally soft: untouched size/model controls do not
  override prompt intent. A prompt like `--ar 3:2 --style sprite_sheet` resolves
  to sprite-sheet sizing/style even if Options still visibly show their defaults.

## Local User Context

Known local ComfyUI:

```text
C:\Users\Tomi\tomi\ComfyUI_windows_portable
```

Contains SDXL (+ refiner), DreamShaper 8, RealisticVision V6, Disney/Pixar/comic
checkpoints, `game_icon` / `sketch_it` / `Disney_Style` LoRAs, VAEs, and the
`4x-UltraSharp` / `ESRGAN_4x` upscalers.

## Next Best Work

1. Sprite-sheet helper that slices generated grids into individual frames.
2. Inpaint/outpaint workflow with mask upload.
3. Optional Flux pack: detect FLUX.1-schnell and add its workflow builder.
4. IP-Adapter merge mode (stronger concept fusion than the current blend+img2img).
5. ControlNet Canny/Depth for pose and game-asset structure control.
6. Dockerfile for Linux GPU server deployment.
7. Per-user galleries / per-user image limits.
8. GitHub Actions smoke test (build workflow JSON + run unittests).

## Known Limitations

- The UI does not expose every ComfyUI sampler/scheduler on purpose.
- Merge mode is a stock-node blend + img2img harmonize, not IP-Adapter concept fusion.
- ComfyUI startup can take 20-40s while large models load.
- The wrapper never downloads gated models automatically.
- Adult style is a prompt preset only; it is not a legal or safety filter.
- Lightbox zoom is a simple image viewer, not a full editor or crop tool.

## Validation Targets

```bash
python -m unittest discover -s tests
python scripts/doctor.py --comfy-path "C:\Users\Tomi\tomi\ComfyUI_windows_portable"
```

Manual smoke:

```powershell
.\start.ps1 -NoBrowser
.\start.ps1 -Server -NoBrowser
```

- Local mode: studio opens without login; Help and Admin buttons are visible.
- Server mode: first run goes to `/setup`; after admin login, Admin can create a
  single-use invite code.
- Text -> Image: any prompt, Fast quality, 512x512.
- LoRA: select a LoRA chip, generate.
- Upscale: click "Upscale 4x" on a finished image.
- Preview/download: click the image to open the lightbox, zoom in/out, then use
  the separate Download button for the file.
- Delete: click the small "x" on a generated card.
- Merge: switch mode to "Merge Two", upload two images, generate.
