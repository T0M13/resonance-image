from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(command))
    subprocess.check_call(command, cwd=str(cwd) if cwd else None)


def main() -> int:
    parser = argparse.ArgumentParser(description="Optional installer helper for Resonance Image.")
    parser.add_argument("--comfyui-path", default="ComfyUI")
    parser.add_argument("--clone-comfyui", action="store_true")
    parser.add_argument("--install-comfy-deps", action="store_true")
    args = parser.parse_args()

    comfy_path = Path(args.comfyui_path).resolve()
    if args.clone_comfyui and not comfy_path.exists():
        run(["git", "clone", "https://github.com/comfyanonymous/ComfyUI.git", str(comfy_path)])
    elif args.clone_comfyui:
        print(f"ComfyUI already exists: {comfy_path}")

    if args.install_comfy_deps:
        if not (comfy_path / "requirements.txt").exists():
            print(f"No requirements.txt found at {comfy_path}", file=sys.stderr)
            return 2
        run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=comfy_path)

    print("Installer helper finished.")
    print("Model downloads are intentionally manual because many model pages are gated or license-specific.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
