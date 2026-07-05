from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from resonance_image.model_registry import scan_models
from resonance_image.settings import resolve_comfy_path


def main() -> int:
    parser = argparse.ArgumentParser(description="List ComfyUI models visible to Resonance Image.")
    parser.add_argument("--comfy-path", default=None)
    args = parser.parse_args()
    comfy_path = resolve_comfy_path(args.comfy_path)
    print(json.dumps(scan_models(comfy_path), indent=2))
    return 0 if comfy_path else 2


if __name__ == "__main__":
    raise SystemExit(main())
