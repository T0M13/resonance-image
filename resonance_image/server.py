from __future__ import annotations

import argparse
import atexit
import base64
import json
import mimetypes
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from resonance_image.comfy_client import ComfyClient, ComfyError
from resonance_image.model_registry import (
    QUALITY_PRESETS,
    RECOMMENDED_MODELS,
    STYLE_PRESETS,
    choose_default_checkpoint,
    choose_default_upscaler,
    scan_models,
)
from resonance_image.prompt_magic import build_negative, enhance_prompt, parse_prompt
from resonance_image.settings import DATA_DIR, LOG_DIR, STATIC_DIR, Settings, resolve_comfy_path
from resonance_image.workflows import (
    build_img2img_workflow,
    build_merge_workflow,
    build_txt2img_workflow,
    build_upscale_workflow,
)


class AppState:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = ComfyClient(settings.comfy_url)
        self.jobs_path = DATA_DIR / "jobs.json"
        self.lock = threading.Lock()
        self.jobs: dict[str, dict] = self._load_jobs()
        self.models = scan_models(settings.comfy_path)
        self.comfy_process: subprocess.Popen | None = None

    def _load_jobs(self) -> dict[str, dict]:
        if not self.jobs_path.exists():
            return {}
        try:
            return json.loads(self.jobs_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def save_jobs(self) -> None:
        DATA_DIR.mkdir(exist_ok=True)
        with self.lock:
            payload = json.dumps(self.jobs, indent=2, sort_keys=True)
        self.jobs_path.write_text(payload, encoding="utf-8")

    def refresh_models(self) -> None:
        self.models = scan_models(self.settings.comfy_path)

    def stop_comfy(self) -> None:
        proc = self.comfy_process
        if not proc or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


STATE: AppState


def comfy_command(settings: Settings) -> tuple[list[str], Path] | None:
    comfy_path = settings.comfy_path
    if comfy_path is None:
        return None

    comfy_input = DATA_DIR / "comfy-input"
    comfy_output = DATA_DIR / "comfy-output"
    comfy_temp = DATA_DIR / "comfy-temp"
    for directory in (comfy_input, comfy_output, comfy_temp):
        directory.mkdir(parents=True, exist_ok=True)

    portable_main = comfy_path / "ComfyUI" / "main.py"
    direct_main = comfy_path / "main.py"
    portable_python = comfy_path / "python_embeded" / ("python.exe" if settings.is_windows else "python")
    python_exe = portable_python if portable_python.exists() else Path(sys.executable)

    if portable_main.exists():
        cwd = comfy_path
        args = [str(python_exe)]
        if portable_python.exists():
            args.append("-s")
        args.extend(
            [
                "ComfyUI/main.py",
                "--listen",
                settings.comfy_host,
                "--port",
                str(settings.comfy_port),
                "--preview-method",
                "auto",
                "--input-directory",
                str(comfy_input),
                "--output-directory",
                str(comfy_output),
                "--temp-directory",
                str(comfy_temp),
                "--windows-standalone-build",
                "--disable-auto-launch",
            ]
        )
    elif direct_main.exists():
        cwd = comfy_path
        args = [
            str(python_exe),
            "main.py",
            "--listen",
            settings.comfy_host,
            "--port",
            str(settings.comfy_port),
            "--preview-method",
            "auto",
            "--input-directory",
            str(comfy_input),
            "--output-directory",
            str(comfy_output),
            "--temp-directory",
            str(comfy_temp),
        ]
    else:
        return None

    if settings.device == "cpu":
        args.append("--cpu")
    return args, cwd


def maybe_start_comfy(state: AppState) -> None:
    if state.client.is_up() or not state.settings.auto_start_comfy:
        return

    command = comfy_command(state.settings)
    if command is None:
        return
    args, cwd = command
    LOG_DIR.mkdir(exist_ok=True)
    out = (LOG_DIR / "comfy.out.log").open("ab")
    err = (LOG_DIR / "comfy.err.log").open("ab")
    state.comfy_process = subprocess.Popen(args, cwd=str(cwd), stdout=out, stderr=err)

    for _ in range(120):
        if state.client.is_up():
            return
        if state.comfy_process.poll() is not None:
            return
        time.sleep(1)


def send_signal(signum, frame) -> None:  # type: ignore[no-untyped-def]
    STATE.stop_comfy()
    raise SystemExit(0)


def upload_data_url(data_url: str, name: str) -> str:
    """Decode a base64 data URL and upload it to the ComfyUI input folder.

    Returns the reference string LoadImage expects (name, or subfolder/name).
    """
    raw = data_url
    if "," in raw:
        raw = raw.split(",", 1)[1]
    uploaded = STATE.client.upload_image(base64.b64decode(raw), name)
    up_name = uploaded.get("name") or name
    subfolder = uploaded.get("subfolder") or ""
    return f"{subfolder}/{up_name}" if subfolder else up_name


class Handler(BaseHTTPRequestHandler):
    server_version = "ResonanceImage/0.1"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        LOG_DIR.mkdir(exist_ok=True)
        line = "%s - %s\n" % (self.log_date_time_string(), fmt % args)
        with (LOG_DIR / "access.log").open("a", encoding="utf-8") as handle:
            handle.write(line)

    def do_GET(self) -> None:  # noqa: N802
        try:
            self.route_get()
        except Exception as exc:  # noqa: BLE001
            self.send_json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:  # noqa: N802
        try:
            self.route_post()
        except Exception as exc:  # noqa: BLE001
            self.send_json({"error": str(exc)}, status=500)

    def route_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/":
            return self.send_file(STATIC_DIR / "index.html")
        if path.startswith("/static/"):
            safe = Path(unquote(path.removeprefix("/static/")))
            return self.send_file(STATIC_DIR / safe)
        if path == "/api/status":
            return self.api_status()
        if path == "/api/gallery":
            return self.api_gallery()
        if path.startswith("/api/jobs/"):
            return self.api_job(path.rsplit("/", 1)[-1])
        if path == "/api/view":
            params = parse_qs(parsed.query)
            return self.api_view(params)
        self.send_error(404)

    def route_post(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/generate":
            return self.api_generate()
        if parsed.path == "/api/upscale":
            return self.api_upscale()
        if parsed.path == "/api/refresh-models":
            STATE.refresh_models()
            return self.api_status()
        self.send_error(404)

    def send_json(self, payload: dict | list, status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return

    def send_file(self, path: Path) -> None:
        base = STATIC_DIR.resolve()
        target = path.resolve()
        if base not in target.parents and target != base:
            self.send_error(403)
            return
        if not target.exists() or not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8")) if raw else {}

    def api_status(self) -> None:
        comfy_stats = STATE.client.system_stats()
        STATE.refresh_models()
        self.send_json(
            {
                "app": {"name": "Resonance Image", "version": "0.1.0"},
                "comfy": {
                    "up": comfy_stats is not None,
                    "url": STATE.settings.comfy_url,
                    "path": str(STATE.settings.comfy_path) if STATE.settings.comfy_path else None,
                    "stats": comfy_stats,
                },
                "models": STATE.models,
                "default_checkpoint": choose_default_checkpoint(STATE.models),
                "default_upscaler": choose_default_upscaler(STATE.models),
                "styles": STYLE_PRESETS,
                "quality_presets": QUALITY_PRESETS,
                "recommended_models": RECOMMENDED_MODELS,
            }
        )

    def api_gallery(self) -> None:
        with STATE.lock:
            jobs = sorted(STATE.jobs.values(), key=lambda item: item.get("created_at", 0), reverse=True)
        self.send_json({"jobs": jobs[:100]})

    def api_generate(self) -> None:
        body = self.read_json()
        if not STATE.client.is_up():
            self.send_json({"error": "ComfyUI is offline. Start it or run the launcher with auto-start enabled."}, status=503)
            return

        raw_prompt = str(body.get("prompt") or "").strip()
        if not raw_prompt:
            self.send_json({"error": "Prompt is required."}, status=400)
            return

        plan = parse_prompt(raw_prompt)
        style = str(body.get("style") or plan.style or "auto")
        quality_id = str(body.get("quality") or "balanced")
        quality = QUALITY_PRESETS.get(quality_id, QUALITY_PRESETS["balanced"])
        checkpoint = str(body.get("checkpoint") or plan.model or choose_default_checkpoint(STATE.models) or "")
        if not checkpoint:
            self.send_json({"error": "No checkpoint model found in ComfyUI/models/checkpoints."}, status=400)
            return

        width = int(body.get("width") or plan.width)
        height = int(body.get("height") or plan.height)
        if style in STYLE_PRESETS and not body.get("width") and not body.get("height"):
            width, height = STYLE_PRESETS[style].get("size", [width, height])
        seed = int(body.get("seed") or plan.seed)
        steps = int(body.get("steps") or plan.steps or quality["steps"])
        cfg = float(body.get("cfg") or plan.cfg or quality["cfg"])
        sampler = str(body.get("sampler") or quality["sampler"])
        scheduler = str(body.get("scheduler") or quality["scheduler"])
        batch_size = int(body.get("batch_size") or plan.batch_size)
        denoise = float(body.get("denoise") or plan.denoise)
        loras = [item for item in body.get("loras", plan.loras) if item]

        positive = enhance_prompt(plan.prompt, style)
        negative = build_negative(str(body.get("negative") or plan.negative), style)
        job_id = uuid.uuid4().hex
        filename_prefix = f"resonance_image_{job_id[:10]}"

        mode = str(body.get("mode") or "txt2img")
        source_image_name = None
        if mode == "img2img":
            image_data = body.get("image_data")
            if not image_data:
                self.send_json({"error": "Image-to-image mode needs an uploaded image."}, status=400)
                return
            source_image_name = upload_data_url(str(image_data), f"{job_id}_src.png")
            workflow = build_img2img_workflow(
                checkpoint=checkpoint,
                source_image=source_image_name,
                prompt=positive,
                negative=negative,
                seed=seed,
                steps=steps,
                cfg=cfg,
                sampler=sampler,
                scheduler=scheduler,
                denoise=denoise,
                loras=loras,
                filename_prefix=filename_prefix,
            )
        elif mode == "merge":
            image_data = body.get("image_data")
            image_data_b = body.get("image_data_b")
            if not image_data or not image_data_b:
                self.send_json({"error": "Merge mode needs two uploaded images."}, status=400)
                return
            image_a = upload_data_url(str(image_data), f"{job_id}_a.png")
            image_b = upload_data_url(str(image_data_b), f"{job_id}_b.png")
            source_image_name = f"{image_a} + {image_b}"
            blend_factor = float(body.get("blend_factor") or 0.5)
            merge_denoise = float(body.get("denoise") or 0.55)
            workflow = build_merge_workflow(
                checkpoint=checkpoint,
                image_a=image_a,
                image_b=image_b,
                prompt=positive,
                negative=negative,
                width=width,
                height=height,
                seed=seed,
                steps=steps,
                cfg=cfg,
                sampler=sampler,
                scheduler=scheduler,
                denoise=merge_denoise,
                blend_factor=blend_factor,
                loras=loras,
                filename_prefix=filename_prefix,
            )
        else:
            workflow = build_txt2img_workflow(
                checkpoint=checkpoint,
                prompt=positive,
                negative=negative,
                width=width,
                height=height,
                seed=seed,
                steps=steps,
                cfg=cfg,
                sampler=sampler,
                scheduler=scheduler,
                batch_size=batch_size,
                loras=loras,
                filename_prefix=filename_prefix,
            )

        queued = STATE.client.queue_prompt(workflow)
        prompt_id = queued.get("prompt_id")
        job = {
            "id": job_id,
            "prompt_id": prompt_id,
            "status": "queued",
            "created_at": time.time(),
            "prompt": raw_prompt,
            "positive": positive,
            "negative": negative,
            "style": style,
            "quality": quality_id,
            "checkpoint": checkpoint,
            "loras": loras,
            "mode": mode,
            "source_image": source_image_name,
            "width": width,
            "height": height,
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler": sampler,
            "scheduler": scheduler,
            "images": [],
            "error": None,
        }
        with STATE.lock:
            STATE.jobs[job_id] = job
        STATE.save_jobs()
        self.send_json({"job": job})

    def api_upscale(self) -> None:
        body = self.read_json()
        if not STATE.client.is_up():
            self.send_json({"error": "ComfyUI is offline. Start it before upscaling."}, status=503)
            return

        filename = str(body.get("filename") or "")
        if not filename:
            self.send_json({"error": "filename is required to upscale."}, status=400)
            return
        subfolder = str(body.get("subfolder") or "")
        folder_type = str(body.get("type") or "output")
        upscale_model = str(body.get("upscale_model") or choose_default_upscaler(STATE.models) or "")
        if not upscale_model:
            self.send_json({"error": "No upscale model found in ComfyUI/models/upscale_models."}, status=400)
            return

        try:
            data, _content_type = STATE.client.fetch_image(filename, subfolder, folder_type)
        except ComfyError as exc:
            self.send_json({"error": f"Could not read source image: {exc}"}, status=502)
            return

        job_id = uuid.uuid4().hex
        input_name = upload_data_url(
            "data:image/png;base64," + base64.b64encode(data).decode("ascii"),
            f"{job_id}_up.png",
        )
        filename_prefix = f"resonance_upscale_{job_id[:10]}"
        workflow = build_upscale_workflow(
            image_name=input_name,
            upscale_model=upscale_model,
            filename_prefix=filename_prefix,
        )
        queued = STATE.client.queue_prompt(workflow)
        job = {
            "id": job_id,
            "prompt_id": queued.get("prompt_id"),
            "status": "queued",
            "created_at": time.time(),
            "prompt": f"Upscale ({upscale_model}): {filename}",
            "mode": "upscale",
            "checkpoint": upscale_model,
            "source_image": filename,
            "width": None,
            "height": None,
            "seed": None,
            "images": [],
            "error": None,
        }
        with STATE.lock:
            STATE.jobs[job_id] = job
        STATE.save_jobs()
        self.send_json({"job": job})

    def api_job(self, job_id: str) -> None:
        with STATE.lock:
            job = STATE.jobs.get(job_id)
        if not job:
            self.send_json({"error": "Job not found."}, status=404)
            return

        prompt_id = job.get("prompt_id")
        if prompt_id and job.get("status") not in {"done", "failed"}:
            try:
                history = STATE.client.history(prompt_id)
                record = history.get(prompt_id)
                if record:
                    status = record.get("status", {})
                    if status.get("completed"):
                        images = extract_images(record)
                        job["images"] = images
                        job["status"] = "done" if images else "failed"
                        if not images:
                            job["error"] = "ComfyUI completed without image outputs."
                    else:
                        job["status"] = status.get("status_str") or "running"
            except ComfyError as exc:
                job["status"] = "error"
                job["error"] = str(exc)
            with STATE.lock:
                STATE.jobs[job_id] = job
            STATE.save_jobs()
        self.send_json({"job": job})

    def api_view(self, params: dict[str, list[str]]) -> None:
        filename = params.get("filename", [""])[0]
        subfolder = params.get("subfolder", [""])[0]
        folder_type = params.get("type", ["output"])[0]
        if not filename:
            self.send_json({"error": "filename is required"}, status=400)
            return
        data, content_type = STATE.client.fetch_image(filename, subfolder, folder_type)
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def extract_images(history_record: dict) -> list[dict]:
    images: list[dict] = []
    for node_output in history_record.get("outputs", {}).values():
        for image in node_output.get("images", []):
            filename = image.get("filename")
            subfolder = image.get("subfolder", "")
            folder_type = image.get("type", "output")
            if not filename:
                continue
            query = f"filename={filename}&subfolder={subfolder}&type={folder_type}"
            images.append(
                {
                    "filename": filename,
                    "subfolder": subfolder,
                    "type": folder_type,
                    "url": f"/api/view?{query}",
                }
            )
    return images


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Resonance Image local web UI.")
    parser.add_argument("--app-host", default=os.environ.get("RI_APP_HOST", "127.0.0.1"))
    parser.add_argument("--app-port", type=int, default=int(os.environ.get("RI_APP_PORT", "7860")))
    parser.add_argument("--comfy-host", default=os.environ.get("RI_COMFY_HOST", "127.0.0.1"))
    parser.add_argument("--comfy-port", type=int, default=int(os.environ.get("RI_COMFY_PORT", "8188")))
    parser.add_argument("--comfy-path", default=os.environ.get("RI_COMFYUI_PATH") or os.environ.get("COMFYUI_PATH"))
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default=os.environ.get("RI_DEVICE", "auto"))
    parser.add_argument("--start-comfy", action="store_true", default=os.environ.get("RI_AUTO_START_COMFY") == "1")
    parser.add_argument("--open", action="store_true", default=os.environ.get("RI_OPEN_BROWSER") == "1")
    return parser.parse_args()


def main() -> None:
    global STATE
    args = parse_args()
    settings = Settings(
        app_host=args.app_host,
        app_port=args.app_port,
        comfy_host=args.comfy_host,
        comfy_port=args.comfy_port,
        comfy_path=resolve_comfy_path(args.comfy_path),
        device=args.device,
        auto_start_comfy=args.start_comfy,
        open_browser=args.open,
    )
    DATA_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)
    STATE = AppState(settings)
    atexit.register(STATE.stop_comfy)
    signal.signal(signal.SIGINT, send_signal)
    signal.signal(signal.SIGTERM, send_signal)
    maybe_start_comfy(STATE)

    address = (settings.app_host, settings.app_port)
    httpd = ThreadingHTTPServer(address, Handler)
    url = f"http://{settings.app_host}:{settings.app_port}"
    print(f"Resonance Image running at {url}", flush=True)
    print(f"ComfyUI: {settings.comfy_url}", flush=True)
    if settings.open_browser:
        webbrowser.open(url)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
