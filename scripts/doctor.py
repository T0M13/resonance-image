from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from resonance_image.comfy_client import ComfyClient
from resonance_image.model_registry import choose_default_checkpoint, scan_models
from resonance_image.settings import resolve_comfy_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Resonance Image local setup.")
    parser.add_argument("--comfy-path", default=None)
    parser.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    args = parser.parse_args()

    print("Resonance Image Doctor")
    print(f"Python: {sys.version.split()[0]} ({platform.system()})")

    comfy_path = resolve_comfy_path(args.comfy_path)
    if comfy_path:
        print(f"ComfyUI path: {comfy_path}")
    else:
        print("ComfyUI path: not found")

    models = scan_models(comfy_path)
    counts = {key: len(value) for key, value in models.items()}
    print("Model counts:")
    print(json.dumps(counts, indent=2))
    print(f"Default checkpoint: {choose_default_checkpoint(models) or 'none'}")

    client = ComfyClient(args.comfy_url)
    stats = client.system_stats()
    if stats:
        print(f"ComfyUI API: up at {args.comfy_url}")
    else:
        print(f"ComfyUI API: offline at {args.comfy_url}")

    if not comfy_path:
        return 2
    if not choose_default_checkpoint(models):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
