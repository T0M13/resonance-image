from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

from .model_registry import STYLE_PRESETS


ARG_RE = re.compile(r"\s--(?P<key>[a-zA-Z][\w-]*)(?:\s+(?P<value>[^\-].*?))?(?=\s--[a-zA-Z][\w-]*|\s*$)")
MAX_DIMENSION = 1536
MIN_DIMENSION = 384
DIMENSION_STEP = 64
STYLE_ALIASES = {
    "spritesheet": "sprite_sheet",
    "sprite-sheet": "sprite_sheet",
    "sprite_sheet": "sprite_sheet",
    "gameasset": "game_asset",
    "game_asset": "game_asset",
    "game-asset": "game_asset",
}
SIZE_FLAGS = {"ar", "aspect", "w", "width", "h", "height"}


@dataclass(slots=True)
class PromptPlan:
    prompt: str
    flags: set[str] = field(default_factory=set)
    negative: str = ""
    width: int = 1024
    height: int = 1024
    seed: int = field(default_factory=lambda: random.randint(1, 2**31 - 1))
    steps: int | None = None
    cfg: float | None = None
    batch_size: int = 1
    style: str = "auto"
    model: str | None = None
    loras: list[str] = field(default_factory=list)
    denoise: float = 1.0

    def has_flag(self, *names: str) -> bool:
        return any(name in self.flags for name in names)

    def has_size_flag(self) -> bool:
        return any(name in self.flags for name in SIZE_FLAGS)


def _snap(value: int) -> int:
    value = max(MIN_DIMENSION, min(MAX_DIMENSION, value))
    return int(round(value / DIMENSION_STEP) * DIMENSION_STEP)


def size_from_aspect(aspect: str, area: int = 1024 * 1024) -> tuple[int, int]:
    if ":" not in aspect:
        return 1024, 1024
    left, right = aspect.split(":", 1)
    try:
        w_ratio = float(left)
        h_ratio = float(right)
    except ValueError:
        return 1024, 1024
    if w_ratio <= 0 or h_ratio <= 0:
        return 1024, 1024
    width = (area * w_ratio / h_ratio) ** 0.5
    height = width * h_ratio / w_ratio
    return _snap(int(width)), _snap(int(height))


def normalize_style(style: str) -> str:
    key = style.strip().lower().replace(" ", "_")
    return STYLE_ALIASES.get(key, key)


def parse_prompt(raw_prompt: str) -> PromptPlan:
    args: dict[str, str] = {}

    def collect(match: re.Match) -> str:
        key = match.group("key").lower()
        value = (match.group("value") or "true").strip()
        args[key] = value
        return ""

    clean_prompt = ARG_RE.sub(collect, raw_prompt).strip()
    plan = PromptPlan(prompt=clean_prompt, flags=set(args))

    if "ar" in args or "aspect" in args:
        plan.width, plan.height = size_from_aspect(args.get("ar") or args.get("aspect") or "1:1")
    if "w" in args or "width" in args:
        plan.width = _snap(int(float(args.get("w") or args.get("width") or plan.width)))
    if "h" in args or "height" in args:
        plan.height = _snap(int(float(args.get("h") or args.get("height") or plan.height)))
    if "seed" in args:
        plan.seed = int(float(args["seed"]))
    if "steps" in args:
        plan.steps = int(float(args["steps"]))
    if "cfg" in args:
        plan.cfg = float(args["cfg"])
    if "batch" in args:
        plan.batch_size = max(1, min(4, int(float(args["batch"]))))
    if "style" in args:
        plan.style = normalize_style(args["style"])
    if "model" in args:
        plan.model = args["model"].strip()
    if "negative" in args or "no" in args:
        plan.negative = args.get("negative") or args.get("no") or ""
    if "denoise" in args:
        plan.denoise = max(0.05, min(1.0, float(args["denoise"])))
    if "lora" in args:
        plan.loras = [item.strip() for item in args["lora"].split(",") if item.strip()]

    inferred_style = infer_style(clean_prompt)
    if plan.style == "auto" and inferred_style:
        plan.style = inferred_style
    return plan


def infer_style(prompt: str) -> str | None:
    text = prompt.lower()
    clues = {
        "sprite_sheet": ["sprite sheet", "spritesheet", "animation frames", "8 directions", "8 directional", "walk cycle", "run cycle"],
        "icon": ["icon", "app icon", "logo mark"],
        "game_asset": ["game asset", "item asset", "inventory item", "2d asset"],
        "landscape": ["landscape", "environment", "mountain", "forest", "cityscape", "establishing shot"],
        "character": ["character", "full body", "turnaround", "concept art"],
        "photoreal": ["photo", "photoreal", "realistic", "cinematic still"],
        "cartoon": ["cartoon", "pixar", "toon", "cute"],
        "adult": ["nsfw", "adult"],
    }
    for style, words in clues.items():
        if any(word in text for word in words):
            return style
    return None


def _sprite_subject_terms(prompt: str) -> str:
    text = prompt.strip()
    match = re.search(
        r"^(?:a|an|the)?\s*(?P<subject>.+?)\s+(?:sprite sheet|spritesheet|walk cycle|run cycle|animation frames)\b",
        text,
        re.IGNORECASE,
    )
    if not match:
        return "same requested subject repeated across every frame, requested subject remains visible and consistent"
    subject = re.sub(r"\s+", " ", match.group("subject").strip(" ,.;:"))
    if not 3 <= len(subject) <= 80:
        return "same requested subject repeated across every frame, requested subject remains visible and consistent"
    return f"same {subject} repeated across every frame, {subject} remains the main subject"


def enhance_prompt(prompt: str, style: str) -> str:
    preset = STYLE_PRESETS.get(style) or STYLE_PRESETS["auto"]
    terms = preset.get("terms", "")
    parts = [prompt.strip()]
    if terms:
        parts.append(terms)
    if style == "sprite_sheet":
        parts.append(_sprite_subject_terms(prompt))
    return ", ".join(part for part in parts if part)


def build_negative(custom: str, style: str) -> str:
    base = [
        "low quality",
        "blurry",
        "watermark",
        "signature",
        "bad anatomy",
        "extra fingers",
        "distorted face",
        "text artifacts",
    ]
    style_negative = STYLE_PRESETS.get(style, {}).get("negative", "")
    if style_negative:
        base.append(style_negative)
    if custom:
        base.append(custom.strip())
    return ", ".join(part for part in base if part)
