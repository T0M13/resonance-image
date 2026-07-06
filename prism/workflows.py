from __future__ import annotations


def _add_loras(workflow: dict, model_ref: list, clip_ref: list, loras: list[str]) -> tuple[list, list]:
    current_model = model_ref
    current_clip = clip_ref
    for index, lora_name in enumerate(loras):
        node_id = str(20 + index)
        workflow[node_id] = {
            "class_type": "LoraLoader",
            "inputs": {
                "model": current_model,
                "clip": current_clip,
                "lora_name": lora_name,
                "strength_model": 0.75,
                "strength_clip": 0.75,
            },
        }
        current_model = [node_id, 0]
        current_clip = [node_id, 1]
    return current_model, current_clip


def build_txt2img_workflow(
    *,
    checkpoint: str,
    prompt: str,
    negative: str,
    width: int,
    height: int,
    seed: int,
    steps: int,
    cfg: float,
    sampler: str,
    scheduler: str,
    batch_size: int,
    loras: list[str],
    filename_prefix: str,
) -> dict:
    workflow: dict = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": 1,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": checkpoint},
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": width, "height": height, "batch_size": batch_size},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["4", 1]},
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": filename_prefix, "images": ["8", 0]},
        },
    }
    if loras:
        model_ref, clip_ref = _add_loras(workflow, ["4", 0], ["4", 1], loras)
        workflow["3"]["inputs"]["model"] = model_ref
        workflow["6"]["inputs"]["clip"] = clip_ref
        workflow["7"]["inputs"]["clip"] = clip_ref
    return workflow


def build_img2img_workflow(
    *,
    checkpoint: str,
    source_image: str,
    prompt: str,
    negative: str,
    seed: int,
    steps: int,
    cfg: float,
    sampler: str,
    scheduler: str,
    denoise: float,
    loras: list[str],
    filename_prefix: str,
) -> dict:
    workflow: dict = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": denoise,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["12", 0],
            },
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": checkpoint},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["4", 1]},
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": filename_prefix, "images": ["8", 0]},
        },
        "11": {
            "class_type": "LoadImage",
            "inputs": {"image": source_image},
        },
        "12": {
            "class_type": "VAEEncode",
            "inputs": {"pixels": ["11", 0], "vae": ["4", 2]},
        },
    }
    if loras:
        model_ref, clip_ref = _add_loras(workflow, ["4", 0], ["4", 1], loras)
        workflow["3"]["inputs"]["model"] = model_ref
        workflow["6"]["inputs"]["clip"] = clip_ref
        workflow["7"]["inputs"]["clip"] = clip_ref
    return workflow


def build_merge_workflow(
    *,
    checkpoint: str,
    image_a: str,
    image_b: str,
    prompt: str,
    negative: str,
    width: int,
    height: int,
    seed: int,
    steps: int,
    cfg: float,
    sampler: str,
    scheduler: str,
    denoise: float,
    blend_factor: float,
    loras: list[str],
    filename_prefix: str,
) -> dict:
    """Blend two reference images, then harmonize them with an img2img pass.

    Uses only stock ComfyUI nodes so no custom pack is required. Both images are
    scaled to the same target size, blended, encoded to latent, and refined by the
    sampler using the text prompt to fuse the result.
    """
    workflow: dict = {
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": checkpoint},
        },
        "10": {"class_type": "LoadImage", "inputs": {"image": image_a}},
        "11": {"class_type": "LoadImage", "inputs": {"image": image_b}},
        "12": {
            "class_type": "ImageScale",
            "inputs": {"image": ["10", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"},
        },
        "13": {
            "class_type": "ImageScale",
            "inputs": {"image": ["11", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"},
        },
        "14": {
            "class_type": "ImageBlend",
            "inputs": {"image1": ["12", 0], "image2": ["13", 0], "blend_factor": blend_factor, "blend_mode": "normal"},
        },
        "15": {
            "class_type": "VAEEncode",
            "inputs": {"pixels": ["14", 0], "vae": ["4", 2]},
        },
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": denoise,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["15", 0],
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": filename_prefix, "images": ["8", 0]}},
    }
    if loras:
        model_ref, clip_ref = _add_loras(workflow, ["4", 0], ["4", 1], loras)
        workflow["3"]["inputs"]["model"] = model_ref
        workflow["6"]["inputs"]["clip"] = clip_ref
        workflow["7"]["inputs"]["clip"] = clip_ref
    return workflow


def build_upscale_workflow(*, image_name: str, upscale_model: str, filename_prefix: str) -> dict:
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": upscale_model}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"image": ["1", 0], "upscale_model": ["2", 0]}},
        "4": {"class_type": "SaveImage", "inputs": {"filename_prefix": filename_prefix, "images": ["3", 0]}},
    }
