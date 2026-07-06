from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from resonance_image.comfy_client import ComfyClient
from resonance_image.model_registry import (
    choose_default_checkpoint,
    choose_default_upscaler,
    scan_models,
)
from resonance_image.settings import resolve_comfy_path

OK = "[ ok ]"
WARN = "[warn]"


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Resonance Image local setup.")
    parser.add_argument("--comfy-path", default=None)
    parser.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    parser.add_argument("--no-api", action="store_true", help="Skip the ComfyUI API probe (used during startup preflight).")
    args = parser.parse_args()

    print("Resonance Image - self check")
    print(f"{OK} Python {sys.version.split()[0]} ({platform.system()})")

    comfy_path = resolve_comfy_path(args.comfy_path)
    if comfy_path:
        print(f"{OK} ComfyUI found: {comfy_path}")
    else:
        print(f"{WARN} ComfyUI not found. The web UI still starts, but generation is offline.")
        print("       Set RI_COMFYUI_PATH or run: python scripts/install.py --clone-comfyui --comfyui-path ComfyUI")

    models = scan_models(comfy_path)
    counts = {key: len(value) for key, value in models.items()}
    checkpoint = choose_default_checkpoint(models)
    upscaler = choose_default_upscaler(models)

    if checkpoint:
        print(f"{OK} Checkpoints: {counts['checkpoints']} (default: {checkpoint})")
    else:
        print(f"{WARN} No checkpoint models in models/checkpoints. Add an SDXL or SD1.5 .safetensors file.")

    print(
        f"       LoRAs {counts['loras']} | VAE {counts['vae']} | "
        f"ControlNet {counts['controlnet']} | Upscalers {counts['upscale_models']}"
        + (f" (default: {upscaler})" if upscaler else "")
    )

    if not args.no_api:
        client = ComfyClient(args.comfy_url)
        if client.system_stats():
            print(f"{OK} ComfyUI API up at {args.comfy_url}")
        else:
            print(f"{WARN} ComfyUI API offline at {args.comfy_url} (normal before the launcher starts it)")

    if not comfy_path:
        return 2
    if not checkpoint:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
