# Model Strategy

## Goals

- Useful immediately with the models already installed.
- Avoid forced giant downloads on first run.
- Prefer permissive or widely usable model licenses.
- Keep advanced model packs optional.
- Support Windows desktop, Linux GPU servers, and CPU fallback.

## Installed Models Detected Locally

Your current ComfyUI portable folder includes:

- Checkpoints: `sdXL_v10VAEFix.safetensors`, `sd_xl_refiner_1.0.safetensors`, `dreamshaper_8.safetensors`, `realisticVisionV60B1_v51HyperVAE.safetensors`, cartoon/Pixar/comic checkpoints
- LoRAs: `Disney_Style.safetensors`, `game_icon_v1.0.safetensors`, `sketch_it.safetensors`
- Upscalers: `4x-UltraSharp.pth`, `ESRGAN_4x.pth`
- VAEs: `sdxl_vae.safetensors`, `anything-v4.0.vae.pt`, `vaeFtMse840000EmaPruned_vaeFtMse840k.safetensors`
- TAESD preview decoders

## Default Pack

Use `sdXL_v10VAEFix.safetensors` as the default if present.

Why:

- Strong all-round results.
- Normal checkpoint workflow.
- Good for characters, landscapes, icons, game assets, and cartoon prompts.
- Already installed locally.

## Fast / Low-End Pack

Use DreamShaper or SD1.5-class checkpoints for fast drafts and low VRAM.

Tradeoff:

- Faster and lighter.
- Lower prompt fidelity and detail than SDXL/Flux.

## Advanced Pack

Add later as optional workflows:

- FLUX.1-schnell FP8/single-file checkpoint for strong prompt adherence.
- Flux Kontext or Qwen Image Edit for prompt-based image editing.
- Flux Redux or SDXL ReVision for image mixing/reference workflows.
- ControlNet Canny/Depth for pose, outline, and game-asset structure control.
- Dedicated inpaint/fill model for inpaint and outpaint.

## Adult Content

Adult mode should remain a local style preset with clear guardrails:

- Adult subjects only.
- Consensual only.
- No minors, coercion, exploitation, or illegal content.
- Do not ship model weights that have unclear redistribution terms.
