from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


MODEL_EXTENSIONS = {".safetensors", ".ckpt", ".pt", ".pth", ".bin"}
MODEL_DIRS = {
    "checkpoints": "checkpoints",
    "loras": "loras",
    "vae": "vae",
    "controlnet": "controlnet",
    "upscale_models": "upscale_models",
    "diffusion_models": "diffusion_models",
    "text_encoders": "text_encoders",
    "clip_vision": "clip_vision",
    "style_models": "style_models",
}


@dataclass(slots=True)
class ModelFile:
    name: str
    folder: str
    size_mb: float
    modified: float

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "folder": self.folder,
            "size_mb": self.size_mb,
            "modified": self.modified,
        }


STYLE_PRESETS = {
    "auto": {
        "label": "Auto",
        "terms": "",
        "negative": "",
        "size": [1024, 1024],
    },
    "photoreal": {
        "label": "Photoreal",
        "terms": "photorealistic, natural light, detailed materials, realistic skin and fabric, professional color grade",
        "negative": "plastic skin, waxy texture, distorted anatomy, fake reflections",
        "size": [1024, 1024],
    },
    "character": {
        "label": "Character",
        "terms": "full character design, clear silhouette, expressive pose, production art, detailed outfit, clean background",
        "negative": "extra limbs, duplicate face, unreadable costume, cropped feet",
        "size": [832, 1216],
    },
    "landscape": {
        "label": "Landscape",
        "terms": "wide establishing environment, atmospheric depth, layered composition, cinematic lighting, high detail",
        "negative": "flat horizon, muddy details, oversaturated sky",
        "size": [1216, 832],
    },
    "icon": {
        "label": "Icon",
        "terms": "centered app icon, simple readable silhouette, clean vector-like shape, crisp edges, transparent-background friendly",
        "negative": "busy background, tiny text, clutter, low contrast",
        "size": [1024, 1024],
    },
    "game_asset": {
        "label": "Game Asset",
        "terms": "2D game asset, isolated object, clean outline, readable at small size, consistent lighting, asset sheet style",
        "negative": "photobash clutter, watermark, noisy background, inconsistent outline",
        "size": [1024, 1024],
    },
    "sprite_sheet": {
        "label": "Sprite Sheet",
        "terms": "2D sprite sheet, orthographic game-art view, evenly spaced animation frames in a clean grid, consistent subject design across frames, full subject visible in each cell, transparent-background friendly, pixel-art readable",
        "negative": "uneven grid, merged poses, random camera angles, messy background, missing requested subject, inconsistent subject, cropped frames, labels, text",
        "size": [1280, 832],
    },
    "cartoon": {
        "label": "Cartoon",
        "terms": "stylized cartoon illustration, appealing shapes, clean color blocks, lively expression, polished animation concept art",
        "negative": "uncanny realism, muddy colors, overrendered skin",
        "size": [1024, 1024],
    },
    "adult": {
        "label": "Adult",
        "terms": "adult-only mature illustration, consenting adult subjects, tasteful composition, polished lighting",
        "negative": "minor, child, teen, school uniform, non-consensual, coercion, illegal content",
        "size": [1024, 1024],
    },
}


QUALITY_PRESETS = {
    "fast": {
        "label": "Fast",
        "steps": 12,
        "cfg": 5.5,
        "sampler": "euler",
        "scheduler": "normal",
    },
    "balanced": {
        "label": "Balanced",
        "steps": 24,
        "cfg": 7.0,
        "sampler": "dpmpp_2m",
        "scheduler": "karras",
    },
    "high": {
        "label": "High",
        "steps": 36,
        "cfg": 7.5,
        "sampler": "dpmpp_2m_sde",
        "scheduler": "karras",
    },
    "cpu": {
        "label": "CPU Safe",
        "steps": 8,
        "cfg": 5.0,
        "sampler": "euler",
        "scheduler": "normal",
    },
}


RECOMMENDED_MODELS = [
    {
        "name": "SDXL Base 1.0",
        "why": "Best default lightweight-quality balance for general art, assets, characters, and landscapes.",
        "folder": "models/checkpoints",
        "license": "OpenRAIL++",
        "notes": "Use 1024x1024 or similar one-megapixel aspect ratios.",
    },
    {
        "name": "FLUX.1-schnell",
        "why": "Strong prompt following and 1-4 step generation under Apache 2.0, but heavier than SDXL.",
        "folder": "models/unet or models/checkpoints for FP8 single-file builds",
        "license": "Apache 2.0",
        "notes": "Optional advanced pack; not downloaded automatically because of size and gated terms.",
    },
    {
        "name": "DreamShaper / SD1.5 class",
        "why": "Very light and fast fallback for older GPUs, icons, sketches, and quick drafts.",
        "folder": "models/checkpoints",
        "license": "Model-specific",
        "notes": "Quality is lower than SDXL/Flux but useful on constrained machines.",
    },
]


def model_root(comfy_path: Path | None) -> Path | None:
    if comfy_path is None:
        return None
    if (comfy_path / "ComfyUI" / "models").exists():
        return comfy_path / "ComfyUI" / "models"
    if (comfy_path / "models").exists():
        return comfy_path / "models"
    return None


def scan_models(comfy_path: Path | None) -> dict[str, list[dict]]:
    root = model_root(comfy_path)
    result: dict[str, list[dict]] = {key: [] for key in MODEL_DIRS}
    if root is None:
        return result

    for key, folder in MODEL_DIRS.items():
        base = root / folder
        if not base.exists():
            continue
        files: list[ModelFile] = []
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in MODEL_EXTENSIONS:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            files.append(
                ModelFile(
                    name=path.relative_to(base).as_posix(),
                    folder=key,
                    size_mb=round(stat.st_size / (1024 * 1024), 1),
                    modified=stat.st_mtime,
                )
            )
        result[key] = [item.to_dict() for item in sorted(files, key=lambda item: item.name.lower())]
    return result


def choose_default_checkpoint(models: dict[str, list[dict]]) -> str | None:
    checkpoints = [item["name"] for item in models.get("checkpoints", [])]
    if not checkpoints:
        return None
    priority = [
        "sdXL_v10VAEFix.safetensors",
        "sd_xl_base_1.0.safetensors",
        "sdxl",
        "dreamshaper",
        "realisticvision",
    ]
    lower = {name.lower(): name for name in checkpoints}
    for item in priority:
        if item.lower() in lower:
            return lower[item.lower()]
        for name in checkpoints:
            if item.lower() in name.lower():
                return name
    return checkpoints[0]


def choose_checkpoint_for_style(models: dict[str, list[dict]], style: str) -> str | None:
    checkpoints = [item["name"] for item in models.get("checkpoints", [])]
    usable = [name for name in checkpoints if "refiner" not in name.lower()] or checkpoints
    if not usable:
        return None
    priority_by_style = {
        "photoreal": ["realisticvision", "sdxl", "sd_xl_base"],
        "character": ["dreamshaper", "comic", "disney", "pixar", "sdxl"],
        "landscape": ["sdxl", "dreamshaper"],
        "icon": ["dreamshaper", "game", "comic", "pixar", "sdxl"],
        "game_asset": ["dreamshaper", "game", "comic", "pixar", "sdxl"],
        "sprite_sheet": ["dreamshaper", "comic", "pixar", "disney", "sdxl"],
        "cartoon": ["disney", "pixar", "comic", "dreamshaper", "sdxl"],
        "adult": ["realisticvision", "dreamshaper", "sdxl"],
    }
    for preference in priority_by_style.get(style, []):
        for name in usable:
            if preference in name.lower():
                return name
    return choose_default_checkpoint(models)


def choose_default_upscaler(models: dict[str, list[dict]]) -> str | None:
    upscalers = [item["name"] for item in models.get("upscale_models", [])]
    if not upscalers:
        return None
    priority = ["4x-ultrasharp", "ultrasharp", "4x", "esrgan"]
    for pref in priority:
        for name in upscalers:
            if pref in name.lower():
                return name
    return upscalers[0]
