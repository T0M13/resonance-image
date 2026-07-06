from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = PROJECT_ROOT / "prism" / "static"
DATA_DIR = PROJECT_ROOT / "data"
LOG_DIR = PROJECT_ROOT / "logs"


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def default_comfy_candidates() -> list[Path]:
    home = Path.home()
    candidates = [
        Path(os.environ.get("COMFYUI_PATH", "")),
        Path(os.environ.get("PRISM_COMFYUI_PATH", "")),
        PROJECT_ROOT / "ComfyUI_windows_portable",
        PROJECT_ROOT / "ComfyUI",
        PROJECT_ROOT.parent / "ComfyUI_windows_portable",
        PROJECT_ROOT.parent / "ComfyUI",
        home / "ComfyUI_windows_portable",
        home / "ComfyUI",
        home / "tomi" / "ComfyUI_windows_portable",
    ]
    return [path for path in candidates if str(path)]


def resolve_comfy_path(value: str | None = None) -> Path | None:
    candidates = [Path(value)] if value else default_comfy_candidates()
    for path in candidates:
        try:
            if (path / "ComfyUI" / "main.py").exists() or (path / "main.py").exists():
                return path.resolve()
        except OSError:
            continue
    return None


@dataclass(slots=True)
class Settings:
    app_host: str = "127.0.0.1"
    app_port: int = 7860
    comfy_host: str = "127.0.0.1"
    comfy_port: int = 8188
    comfy_path: Path | None = None
    device: str = "auto"
    auto_start_comfy: bool = False
    open_browser: bool = False
    server_mode: bool = False
    auth_enabled: bool = False
    image_ttl_hours: float = 24.0
    cleanup_enabled: bool = True

    @property
    def comfy_url(self) -> str:
        return f"http://{self.comfy_host}:{self.comfy_port}"

    @property
    def is_windows(self) -> bool:
        return platform.system().lower() == "windows"

    @classmethod
    def from_env(cls) -> "Settings":
        comfy_path = resolve_comfy_path()
        server_mode = env_bool("PRISM_SERVER", False)
        return cls(
            app_host=os.environ.get("PRISM_APP_HOST", "127.0.0.1"),
            app_port=int(os.environ.get("PRISM_APP_PORT", "7860")),
            comfy_host=os.environ.get("PRISM_COMFY_HOST", "127.0.0.1"),
            comfy_port=int(os.environ.get("PRISM_COMFY_PORT", "8188")),
            comfy_path=comfy_path,
            device=os.environ.get("PRISM_DEVICE", "auto"),
            auto_start_comfy=env_bool("PRISM_AUTO_START_COMFY", False),
            open_browser=env_bool("PRISM_OPEN_BROWSER", False),
            server_mode=server_mode,
            # Auth defaults on in server mode; PRISM_AUTH can force it either way.
            auth_enabled=env_bool("PRISM_AUTH", server_mode),
            image_ttl_hours=float(os.environ.get("PRISM_IMAGE_TTL_HOURS", "24")),
            # Cleanup defaults on in server mode.
            cleanup_enabled=env_bool("PRISM_CLEANUP", server_mode),
        )
