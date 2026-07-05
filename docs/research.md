# Research Notes

Checked on 2026-07-05.

## ComfyUI

- ComfyUI is the right engine because it already supports text-to-image, image editing, inpainting, ControlNet, upscalers, LoRAs, Flux, SDXL, SD3/3.5, Qwen Image/Edit, and more through reusable workflows.
- It has official Windows portable builds and manual Windows/Linux install paths.
- It exposes API endpoints that the included examples use: `/prompt`, `/history/{prompt_id}`, `/view`, and websocket progress.
- It supports CPU mode with `--cpu`, preview mode with `--preview-method auto`, and model search paths through `extra_model_paths.yaml`.

Sources:

- ComfyUI README: https://github.com/comfyanonymous/ComfyUI
- ComfyUI API examples in `script_examples/`: https://github.com/comfyanonymous/ComfyUI/tree/master/script_examples

## SDXL

- SDXL remains the best default for a lightweight open local stack because it runs from normal checkpoint workflows and targets about one megapixel generation.
- ComfyUI's SDXL examples recommend `1024x1024` or similar one-megapixel aspect ratios such as `896x1152`.

Sources:

- ComfyUI SDXL examples: https://comfyanonymous.github.io/ComfyUI_examples/sdxl/
- Stability AI SDXL model card: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0

## Flux

- FLUX.1-schnell is Apache 2.0 and designed for high-quality 1-4 step generation, but it is a 12B parameter model and is not lightweight enough to force into first install.
- ComfyUI's Flux examples document full and FP8/single-file options, plus Kontext editing, Fill/inpaint, Redux image prompting, Canny, Depth, and community ControlNets.
- Recommendation: make Flux an optional advanced model pack after the SDXL-first project works.

Sources:

- FLUX.1-schnell model card: https://huggingface.co/black-forest-labs/FLUX.1-schnell
- ComfyUI Flux examples: https://comfyanonymous.github.io/ComfyUI_examples/flux/

## Product Decision

Version 0.1 wraps existing local ComfyUI rather than vendoring it. This keeps the repo small, license-clean, and server-friendly.

The first workflows use native ComfyUI nodes only:

- `CheckpointLoaderSimple`
- `CLIPTextEncode`
- `EmptyLatentImage`
- `KSampler`
- `VAEDecode`
- `SaveImage`
- `LoadImage`
- `VAEEncode`
- optional `LoraLoader`

Advanced editing and image-merge workflows should be added as optional packs because they depend on larger models and custom nodes.
