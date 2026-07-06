# Handoff

## Current State

The repo is a working v0.2 local ComfyUI-backed image generator with an optional
server mode (auth + retention). Verified end-to-end on an RTX 4070: txt2img,
img2img, merge, upscale, LoRA all produce real images; the full auth flow
(setup / login / invite / register / admin gating / logout) and cleanup were
exercised over HTTP.

Implemented:

- Python standard-library web server (no runtime pip deps)
- Dark amber/gold prompt-first web UI (restyled to match the Resonance audio app)
  with three modes: Text -> Image, Image -> Image, Merge Two
- LoRA picker, Upscale 4x button (`/api/upscale`), reuse-prompt shortcut
- ComfyUI auto-start, GPU/CPU auto-detect, first-run preflight in both launchers
- Model scanning, txt2img / img2img / merge / upscale workflow builders
- Job persistence, image proxy
- **Server mode** (`--server`, or `PRISM_SERVER=1`):
  - Auth in `prism/auth.py` — scrypt users, 7-day cookie sessions, single-use
    invite codes, admin panel. Static pages: `login.html`, `setup.html`,
    `admin.html`. Gating lives in `Handler.gate()` / `route_get` / `route_post`.
  - Retention in `prism/retention.py` — background thread deletes images + job
    records older than `PRISM_IMAGE_TTL_HOURS` (default 24); admin "Clean up now".
  - `logs/service.log` records every start/stop.
- Research / model / architecture / usage / server docs, unit tests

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
6. Dockerfile for Linux GPU server deployment (auth + retention are ready for it).
7. Per-user galleries / per-user image limits (auth already tags who is signed in).
8. GitHub Actions smoke test (build workflow JSON + run unittests) after publishing.

## Known Limitations

- The UI does not expose every ComfyUI sampler/scheduler on purpose.
- Merge mode is a stock-node blend + img2img harmonize, not IP-Adapter concept fusion.
- ComfyUI startup can take 20-40s while large models load.
- The wrapper never downloads gated models automatically.
- Adult style is a prompt preset only; it is not a legal or safety filter.

## Validation Targets

```bash
python -m unittest discover -s tests
python scripts/doctor.py --comfy-path "C:\Users\Tomi\tomi\ComfyUI_windows_portable"
```

Manual smoke: launch, then exercise each mode.

```powershell
.\start.ps1 -NoBrowser
```

- Text -> Image: any prompt, Fast quality, 512x512.
- LoRA: select a LoRA chip, generate.
- Upscale: click "Upscale 4x" on a finished image (expect 4x dimensions).
- Merge: switch mode to "Merge Two", upload two images, generate.
