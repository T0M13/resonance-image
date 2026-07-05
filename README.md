# Resonance Image

Local open-source image studio built around ComfyUI.

Resonance Image gives ComfyUI a simple prompt-first web UI: type an idea, pick a style and model, and generate images without touching node graphs. It can start an existing ComfyUI install, scan installed models, queue workflows through the ComfyUI API, and show finished images in a local gallery.

## Current Features

- One-command launch on Windows and Linux
- Uses an existing ComfyUI folder when available
- Auto-detects NVIDIA GPU vs CPU-safe mode in the launcher
- Text-to-image workflow generation with installed checkpoint models
- Image-to-image upload workflow with denoise control
- Midjourney-style prompt flags: `--ar`, `--w`, `--h`, `--seed`, `--steps`, `--cfg`, `--style`, `--negative`, `--batch`
- Style presets for photoreal, characters, landscapes, icons, game assets, sprite sheets, cartoon, and adult-only work
- Model scanner for checkpoints, LoRAs, VAEs, ControlNet, upscalers, text encoders, Flux-style diffusion models, and style models
- Persistent local job history in `data/jobs.json`

## Windows Start

Double-click:

```powershell
Start Resonance Image.cmd
```

Or run:

```powershell
powershell.exe -ExecutionPolicy Bypass -NoProfile -File .\start.ps1
```

Your current ComfyUI portable path is auto-detected if it exists:

```text
C:\Users\Tomi\tomi\ComfyUI_windows_portable
```

Open:

```text
http://127.0.0.1:7860
```

Stop:

```powershell
powershell.exe -ExecutionPolicy Bypass -NoProfile -File .\stop.ps1
```

## Linux / Server Start

```bash
chmod +x start.sh stop.sh
./start.sh --server --comfy-path /opt/ComfyUI
```

Open:

```text
http://SERVER_IP:7860
```

Stop:

```bash
./stop.sh
```

## Manual Run

No Python packages are required for the wrapper itself.

```bash
python -m resonance_image.server --comfy-path /path/to/ComfyUI --start-comfy --open
```

If ComfyUI is already running:

```bash
python -m resonance_image.server --comfy-port 8188
```

## Model Defaults

The app chooses the first useful checkpoint it finds, with this preference:

1. `sdXL_v10VAEFix.safetensors`
2. SDXL-like checkpoint names
3. DreamShaper-like checkpoint names
4. RealisticVision-like checkpoint names
5. First checkpoint found

Recommended base stack:

- SDXL for default general generation
- SD1.5/DreamShaper-class models for low VRAM or CPU fallback
- FLUX.1-schnell as an optional advanced pack when disk/RAM/VRAM allow it

See [docs/model-strategy.md](docs/model-strategy.md).

## Content Boundary

This is a local tool and does not phone home. Adult-only generation is supported as a style preset, but illegal, minor-related, non-consensual, or abusive sexual content should not be generated or distributed. Model licenses and local laws remain the operator's responsibility.

## GitHub

This folder is ready to publish as a repo. Example:

```bash
gh repo create T0M13/resonance-image --public --source . --remote origin --push
```

Run that from this folder after confirming the GitHub account and repo name.
