# Handoff

## Current State

The repo is a working v0.1 scaffold for a local ComfyUI-backed image generator.

Implemented:

- Python standard-library web server
- Static web UI
- ComfyUI auto-start support
- Windows and Linux launchers
- Model scanning
- Text-to-image workflow
- Image-to-image workflow
- Job persistence
- Image proxy
- Research/model/architecture docs

## Local User Context

Known local ComfyUI:

```text
C:\Users\Tomi\tomi\ComfyUI_windows_portable
```

This folder already contains SDXL, SDXL refiner, DreamShaper, RealisticVision, cartoon/comic checkpoints, game icon/sketch/Disney LoRAs, VAEs, and upscalers.

## Next Best Work

1. Add workflow presets for installed LoRAs.
2. Add upscale button using `4x-UltraSharp.pth`.
3. Add sprite-sheet helper that slices generated grids into frames.
4. Add inpaint/outpaint workflow with mask upload.
5. Add optional Flux pack detection and workflow builder.
6. Add Dockerfile for Linux GPU server deployment.
7. Add auth for public servers before exposing beyond LAN.
8. Add GitHub Actions smoke tests after publishing.

## Known Limitations

- The UI is intentionally simple and does not expose every ComfyUI sampler/scheduler.
- Image merge/reference workflows are documented but not fully implemented yet.
- ComfyUI startup can take a while when loading large models.
- The wrapper does not download gated models automatically.
- Adult style is a prompt preset only; it is not a legal or safety filter.

## Validation Targets

Run:

```bash
python -m unittest discover -s tests
python scripts/doctor.py --comfy-path "C:\Users\Tomi\tomi\ComfyUI_windows_portable"
```

Manual smoke:

```powershell
.\start.ps1 -NoBrowser
```

Open `http://127.0.0.1:7860`, generate a small `512x512` CPU-safe image if the machine is busy.
