# Prism

Local open-source image studio built around ComfyUI.

Prism gives ComfyUI a simple prompt-first web UI: type an idea, pick a style and model, and generate images without touching node graphs. It can start an existing ComfyUI install, scan installed models, queue workflows through the ComfyUI API, and show finished images in a local gallery.

## Current Features

- One-command launch on Windows and Linux
- Uses an existing ComfyUI folder when available
- Auto-detects NVIDIA GPU vs CPU-safe mode in the launcher
- First-run self-check (preflight) that reports Python, ComfyUI, and installed models before starting
- Three generation modes in the web UI:
  - **Text -> Image** (txt2img)
  - **Image -> Image** (img2img upload with denoise control)
  - **Merge Two** - blend two reference images and harmonize them with a prompt
- **Upscale 4x** button on any finished image (uses `4x-UltraSharp` / ESRGAN)
- Delete button on each gallery job, plus local **Open folder** for outputs
- **LoRA picker** in the UI - combine any installed LoRAs with a click
- Resonance-style composer: one big prompt field first, advanced controls behind **Options**, **Generate image** below it, and Help/Admin panels in the header
- Midjourney-style prompt flags: `--ar`, `--w`, `--h`, `--seed`, `--steps`, `--cfg`, `--style`, `--negative`, `--batch`, `--lora`, `--denoise`
- Style presets for photoreal, characters, landscapes, icons, game assets, sprite sheets, cartoon, and adult-only work
- Model scanner for checkpoints, LoRAs, VAEs, ControlNet, upscalers, text encoders, Flux-style diffusion models, and style models
- Persistent local job history in `data/jobs.json`, gallery with a reuse-prompt shortcut
- **Server mode**: login (admin + single-use invite codes) and automatic image cleanup after 24h - see [docs/server.md](docs/server.md)
- Dark amber/gold web UI, still zero runtime dependencies (Python standard library + static HTML/CSS/JS)

Full walkthrough and prompt cookbook: **[docs/usage.md](docs/usage.md)**.

## Windows Start

Double-click:

```powershell
Start Prism.cmd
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

## Server Start

Windows:

```powershell
powershell.exe -ExecutionPolicy Bypass -NoProfile -File .\start.ps1 -Server
```

Linux:

```bash
chmod +x start.sh stop.sh
./start.sh --server --comfy-path /opt/ComfyUI
```

`--server` binds all interfaces and turns on **login** (admin + invite codes) and
**24h image cleanup**. On first visit you create the admin at `/setup`, then invite
users from the **Admin** button in the header (or `/admin`). Full guide: **[docs/server.md](docs/server.md)**.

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
python -m prism.server --comfy-path /path/to/ComfyUI --start-comfy --open
```

If ComfyUI is already running:

```bash
python -m prism.server --comfy-port 8188
```

## Self-Check

Both launchers run a preflight before starting. Run it any time on its own:

```bash
python scripts/doctor.py --comfy-path /path/to/ComfyUI
```

It reports Python, whether ComfyUI was found, the default checkpoint, and how many
checkpoints / LoRAs / VAEs / ControlNets / upscalers are installed. Exit code `0`
means ready, `2` means ComfyUI not found, `3` means no checkpoint model.

## HTTP API

The web UI is a thin client over these endpoints (all local):

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/status` | ComfyUI state, installed models, styles, defaults |
| GET | `/api/gallery` | Recent jobs |
| GET | `/api/jobs/{id}` | One job, polled until `done`/`failed` |
| DELETE | `/api/jobs/{id}` | Delete a job and its managed output files |
| GET | `/api/view?filename=...` | Proxy a ComfyUI output image |
| POST | `/api/generate` | Queue txt2img / img2img / merge (JSON body) |
| POST | `/api/upscale` | Upscale an existing image 4x |
| POST | `/api/open-output-folder` | Open `data/comfy-output` on the local desktop |
| POST | `/api/refresh-models` | Re-scan model folders |
| GET/POST/DELETE | `/api/auth` | Session: login / register / setup / logout (server mode) |
| GET/POST | `/api/admin` | Admin: list/create invites, users, run cleanup (admin only) |

`/api/generate` body highlights: `prompt`, `mode` (`txt2img` \| `img2img` \| `merge`),
`style`, `quality`, `checkpoint`, `width`, `height`, `seed`, `negative`,
`loras` (list), `image_data` / `image_data_b` (base64 data URLs for image modes),
`blend_factor` and `denoise` (merge).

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
gh repo create T0M13/prism --public --source . --remote origin --push
```

Run that from this folder after confirming the GitHub account and repo name.
