# Architecture

## Runtime

`resonance_image/server.py` runs one standard-library HTTP server.

Responsibilities:

- Serve `resonance_image/static/`
- Start ComfyUI when requested
- Scan local ComfyUI model folders
- Accept generation requests
- Build ComfyUI workflow JSON
- Queue workflows through ComfyUI `/prompt`
- Poll `/history/{prompt_id}`
- Proxy output images through `/view`
- Persist job metadata to `data/jobs.json`

## Why No Node Build

The user wants lightweight setup across Windows PCs and Linux servers. A static HTML/CSS/JS frontend avoids npm installs, build steps, and dependency drift.

## Workflow Builders

`workflows.py` emits native-node workflows only (no custom nodes required):

- `build_txt2img_workflow`
- `build_img2img_workflow`
- `build_merge_workflow` — scales two images to the target size (`ImageScale`),
  blends them (`ImageBlend`), encodes to latent, and refines with the sampler so
  the two references fuse under the prompt.
- `build_upscale_workflow` — `LoadImage` -> `UpscaleModelLoader` ->
  `ImageUpscaleWithModel` -> `SaveImage`.

All builders optionally stack LoRAs via `_add_loras` (chained `LoraLoader` nodes).

The builders intentionally avoid custom nodes. Optional packs can add ControlNet,
Flux, Redux/IP-Adapter, inpaint, sprite post-processing, and sheet slicing later.

## Upscale Flow

`/api/upscale` takes an existing output image (`filename` / `subfolder` / `type`),
fetches its bytes from ComfyUI, re-uploads them to the input folder, then queues
`build_upscale_workflow`. This keeps upscaling a one-click action on any gallery
image without the browser re-uploading anything.

## Preflight

Both launchers call `scripts/doctor.py --no-api` before starting the server. It
reports Python, ComfyUI path, default checkpoint, and model counts, and returns a
non-zero exit code when ComfyUI or a checkpoint is missing (the launcher warns but
still starts, so the UI is reachable for troubleshooting).

## Prompt Layer

`prompt_magic.py` parses Midjourney-style flags:

- `--ar 16:9`
- `--w 1024`
- `--h 1024`
- `--seed 1234`
- `--steps 24`
- `--cfg 7`
- `--style icon`
- `--negative watermark`
- `--batch 2`

Style presets live in `model_registry.py` so the UI and backend share one source.

## Launcher Flow

Windows:

1. `Start Resonance Image.cmd`
2. `start.ps1`
3. Detect CUDA or CPU
4. Resolve ComfyUI path
5. Pick Python, preferring ComfyUI portable Python
6. Start `server.py` hidden
7. `server.py` starts ComfyUI if needed
8. Browser opens at `http://127.0.0.1:7860`

Linux:

1. `start.sh`
2. Detect CUDA or CPU
3. Resolve ComfyUI path
4. Start `server.py`

## Data

Ignored runtime data:

- `data/jobs.json`
- `logs/`
- `.resonance-image-pids.json`
- ComfyUI folder
- model weights

Do not commit generated outputs or model files.
