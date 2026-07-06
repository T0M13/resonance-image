from __future__ import annotations

import argparse
import atexit
import base64
import json
import mimetypes
import os
import platform
import signal
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from prism import auth
from prism.comfy_client import ComfyClient, ComfyError
from prism.model_registry import (
    QUALITY_PRESETS,
    RECOMMENDED_MODELS,
    STYLE_PRESETS,
    choose_checkpoint_for_style,
    choose_default_checkpoint,
    choose_default_upscaler,
    scan_models,
)
from prism.prompt_magic import build_negative, enhance_prompt, normalize_style, parse_prompt
from prism.retention import run_cleanup, start_cleanup_thread
from prism.settings import DATA_DIR, LOG_DIR, STATIC_DIR, Settings, env_bool, resolve_comfy_path
from prism.workflows import (
    build_img2img_workflow,
    build_merge_workflow,
    build_txt2img_workflow,
    build_upscale_workflow,
)


def log_service_event(event: str, settings: Settings | None = None) -> None:
    """Append a timestamped line to logs/service.log (start/stop auditing)."""
    LOG_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    parts = [stamp, event]
    if settings is not None:
        mode = "server" if settings.server_mode else "local"
        parts.append(
            f"host={settings.app_host}:{settings.app_port} mode={mode} "
            f"device={settings.device} auth={'on' if settings.auth_enabled else 'off'} "
            f"cleanup={'on' if settings.cleanup_enabled else 'off'} ttl_h={settings.image_ttl_hours}"
        )
    parts.append(f"pid={os.getpid()} node={platform.node()}")
    with (LOG_DIR / "service.log").open("a", encoding="utf-8") as handle:
        handle.write(" | ".join(parts) + "\n")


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
            return json.loads(self.jobs_path.read_text(encoding="utf-8-sig"))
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


def _has_body_value(body: dict, key: str) -> bool:
    value = body.get(key)
    return value is not None and value != ""


def _as_string_list(value: object) -> list[str]:
    if value is None:
        return []
    items = value if isinstance(value, list) else str(value).split(",")
    return [str(item).strip() for item in items if str(item).strip()]


def _unique_strings(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _resolve_style(body: dict, plan) -> str:
    body_style = normalize_style(str(body.get("style") or "auto"))
    if plan.has_flag("style"):
        style = plan.style
    elif body_style != "auto":
        style = body_style
    else:
        style = plan.style or "auto"
    return style if style in STYLE_PRESETS else "auto"


def _safe_comfy_image_path(image: dict) -> Path | None:
    """Resolve a Comfy image record to a managed local file, or None if unsafe."""
    folder_type = str(image.get("type") or "output")
    roots = {
        "output": DATA_DIR / "comfy-output",
        "temp": DATA_DIR / "comfy-temp",
        "input": DATA_DIR / "comfy-input",
    }
    base = roots.get(folder_type)
    filename = str(image.get("filename") or "")
    if base is None or not filename:
        return None
    subfolder = str(image.get("subfolder") or "")
    try:
        target = (base / subfolder / filename).resolve()
        resolved_base = base.resolve()
    except OSError:
        return None
    if target != resolved_base and resolved_base in target.parents:
        return target
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "Prism/0.3"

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

    def do_DELETE(self) -> None:  # noqa: N802
        try:
            path = urlparse(self.path).path
            if path == "/api/auth":
                return self.api_auth_delete()
            if self.gate(path) is None:
                return
            if path.startswith("/api/jobs/"):
                return self.api_job_delete(path.rsplit("/", 1)[-1])
            self.send_error(404)
        except Exception as exc:  # noqa: BLE001
            self.send_json({"error": str(exc)}, status=500)

    def gate(self, path: str, admin: bool = False) -> dict | None:
        """Return the current user, or send a 401/redirect and return None."""
        user = self.current_user()
        is_api = path.startswith("/api/")
        if not user:
            if is_api:
                self.send_json({"error": "Authentication required."}, status=401)
            else:
                self.redirect("/login")
            return None
        if admin and user.get("role") != "admin":
            if is_api:
                self.send_json({"error": "Admin only."}, status=403)
            else:
                self.redirect("/")
            return None
        return user

    def route_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        # --- open routes (no auth) ---
        if path.startswith("/static/"):
            safe = Path(unquote(path.removeprefix("/static/")))
            return self.send_file(STATIC_DIR / safe)
        if path == "/favicon.ico":
            return self.send_file(STATIC_DIR / "favicon.svg")
        if path == "/login":
            return self.send_file(STATIC_DIR / "login.html")
        if path == "/setup":
            return self.send_file(STATIC_DIR / "setup.html")
        if path == "/api/auth/status":
            return self.send_json({"needsSetup": STATE.settings.auth_enabled and not auth.has_admin()})
        if path == "/api/auth":
            return self.api_auth_get()

        # --- admin page ---
        if path == "/admin":
            if self.gate(path, admin=True) is None:
                return
            return self.send_file(STATIC_DIR / "admin.html")
        if path == "/api/admin":
            if self.gate(path, admin=True) is None:
                return
            return self.api_admin_get()

        # --- protected app routes ---
        if self.gate(path) is None:
            return
        if path == "/":
            return self.send_file(STATIC_DIR / "index.html")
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
        path = urlparse(self.path).path

        # --- open auth routes ---
        if path == "/api/auth":
            return self.api_auth_post()

        # --- admin actions ---
        if path == "/api/admin":
            if self.gate(path, admin=True) is None:
                return
            return self.api_admin_post()

        # --- protected app routes ---
        if self.gate(path) is None:
            return
        if path == "/api/generate":
            return self.api_generate()
        if path == "/api/upscale":
            return self.api_upscale()
        if path == "/api/open-output-folder":
            if self.gate(path, admin=True) is None:
                return
            return self.api_open_output_folder()
        if path == "/api/refresh-models":
            STATE.refresh_models()
            return self.api_status()
        self.send_error(404)

    def send_json(self, payload: dict | list, status: int = 200, set_cookie: str | None = None) -> None:
        data = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            if set_cookie is not None:
                self.send_header("Set-Cookie", set_cookie)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return

    def redirect(self, location: str) -> None:
        try:
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return

    # -- auth helpers ------------------------------------------------------
    def session_token(self) -> str:
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        morsel = cookie.get(auth.SESSION_COOKIE)
        return morsel.value if morsel else ""

    def current_user(self) -> dict | None:
        if not STATE.settings.auth_enabled:
            return {"username": "local", "role": "admin"}
        return auth.validate_session(self.session_token())

    def set_session_cookie(self, token: str) -> str:
        secure = "; Secure" if STATE.settings.server_mode and self.headers.get("X-Forwarded-Proto") == "https" else ""
        return (
            f"{auth.SESSION_COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/; "
            f"Max-Age={auth.SESSION_TTL_SECONDS}{secure}"
        )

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
        user = self.current_user() or {}
        self.send_json(
            {
                "app": {"name": "Prism", "version": "0.3.0"},
                "comfy": {
                    "up": comfy_stats is not None,
                    "url": STATE.settings.comfy_url,
                    "path": str(STATE.settings.comfy_path) if STATE.settings.comfy_path else None,
                    "stats": comfy_stats,
                },
                "auth": {
                    "enabled": STATE.settings.auth_enabled,
                    "user": user.get("username"),
                    "role": user.get("role"),
                },
                "retention": {
                    "cleanup_enabled": STATE.settings.cleanup_enabled,
                    "ttl_hours": STATE.settings.image_ttl_hours,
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

    def api_open_output_folder(self) -> None:
        if STATE.settings.server_mode:
            self.send_json({"error": "Open folder is only available in local desktop mode."}, status=400)
            return
        output_dir = DATA_DIR / "comfy-output"
        output_dir.mkdir(parents=True, exist_ok=True)
        try:
            if STATE.settings.is_windows:
                os.startfile(output_dir)  # type: ignore[attr-defined]
            elif platform.system().lower() == "darwin":
                subprocess.Popen(["open", str(output_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["xdg-open", str(output_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.send_json({"error": f"Could not open output folder: {exc}"}, status=500)
            return
        self.send_json({"ok": True, "path": str(output_dir)})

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
        style = _resolve_style(body, plan)
        quality_id = str(body.get("quality") or "balanced")
        quality = QUALITY_PRESETS.get(quality_id, QUALITY_PRESETS["balanced"])
        checkpoint_source = plan.model if plan.has_flag("model") else body.get("checkpoint")
        checkpoint = str(checkpoint_source or choose_checkpoint_for_style(STATE.models, style) or choose_default_checkpoint(STATE.models) or "")
        if not checkpoint:
            self.send_json({"error": "No checkpoint model found in ComfyUI/models/checkpoints."}, status=400)
            return

        if plan.has_size_flag():
            width, height = plan.width, plan.height
        elif _has_body_value(body, "width") or _has_body_value(body, "height"):
            width = int(body.get("width") or plan.width)
            height = int(body.get("height") or plan.height)
        elif style in STYLE_PRESETS:
            width, height = STYLE_PRESETS[style].get("size", [plan.width, plan.height])
        else:
            width, height = plan.width, plan.height
        seed = int(plan.seed if plan.has_flag("seed") else body.get("seed") or plan.seed)
        steps = int(plan.steps if plan.has_flag("steps") and plan.steps is not None else body.get("steps") or plan.steps or quality["steps"])
        cfg = float(plan.cfg if plan.has_flag("cfg") and plan.cfg is not None else body.get("cfg") or plan.cfg or quality["cfg"])
        sampler = str(body.get("sampler") or quality["sampler"])
        scheduler = str(body.get("scheduler") or quality["scheduler"])
        batch_size = int(body.get("batch_size") or plan.batch_size)
        denoise = float(plan.denoise if plan.has_flag("denoise") else body.get("denoise") or plan.denoise)
        loras = _unique_strings(plan.loras + _as_string_list(body.get("loras")))

        positive = enhance_prompt(plan.prompt, style)
        custom_negative = ", ".join(part for part in [plan.negative.strip(), str(body.get("negative") or "").strip()] if part)
        negative = build_negative(custom_negative, style)
        job_id = uuid.uuid4().hex
        filename_prefix = f"prism_{job_id[:10]}"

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
            "user": (self.current_user() or {}).get("username") if STATE.settings.auth_enabled else None,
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

    def api_job_delete(self, job_id: str) -> None:
        user = self.current_user() or {}
        with STATE.lock:
            job = STATE.jobs.get(job_id)
            if not job:
                self.send_json({"error": "Job not found."}, status=404)
                return
            owner = job.get("user")
            if STATE.settings.auth_enabled and user.get("role") != "admin" and owner != user.get("username"):
                self.send_json({"error": "You can only delete your own images."}, status=403)
                return
            STATE.jobs.pop(job_id, None)
        STATE.save_jobs()

        removed_files = 0
        for image in job.get("images") or []:
            path = _safe_comfy_image_path(image)
            if not path:
                continue
            try:
                if path.exists() and path.is_file():
                    path.unlink()
                    removed_files += 1
            except OSError:
                continue
        self.send_json({"ok": True, "removed_jobs": 1, "removed_files": removed_files})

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
        filename_prefix = f"prism_upscale_{job_id[:10]}"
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
            "user": (self.current_user() or {}).get("username") if STATE.settings.auth_enabled else None,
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

    # -- auth endpoints ----------------------------------------------------
    def api_auth_get(self) -> None:
        user = self.current_user()
        if not user:
            self.send_json({"user": None})
            return
        self.send_json({"user": {"username": user.get("username"), "role": user.get("role")}})

    def api_auth_post(self) -> None:
        if not STATE.settings.auth_enabled:
            self.send_json({"error": "Auth is disabled on this instance."}, status=400)
            return
        body = self.read_json()
        action = str(body.get("action") or "login")
        username = str(body.get("username") or "").strip()
        password = str(body.get("password") or "")

        if action == "setup":
            if auth.has_admin():
                self.send_json({"error": "Admin already exists."}, status=400)
                return
            if not username or len(password) < 4:
                self.send_json({"error": "Username and a 4+ character password are required."}, status=400)
                return
            auth.create_user(username, password, "admin")
            token = auth.create_session(username)
            self.send_json({"ok": True, "role": "admin"}, set_cookie=self.set_session_cookie(token))
            return

        if action == "register":
            invite = str(body.get("invite") or "")
            if not username or len(password) < 4 or not invite:
                self.send_json({"error": "Username, 4+ char password, and invite code are required."}, status=400)
                return
            if auth.find_user(username):
                self.send_json({"error": "Username already exists"}, status=400)
                return
            if not auth.use_invite(invite, username):
                self.send_json({"error": "Invalid or already-used invite code."}, status=400)
                return
            try:
                auth.create_user(username, password, "user")
            except ValueError as exc:
                self.send_json({"error": str(exc)}, status=400)
                return
            token = auth.create_session(username)
            self.send_json({"ok": True, "role": "user"}, set_cookie=self.set_session_cookie(token))
            return

        # default: login
        user = auth.verify_password(username, password)
        if not user:
            self.send_json({"error": "Invalid credentials."}, status=401)
            return
        token = auth.create_session(username)
        self.send_json({"ok": True, "role": user.get("role")}, set_cookie=self.set_session_cookie(token))

    def api_auth_delete(self) -> None:
        auth.destroy_session(self.session_token())
        expired = f"{auth.SESSION_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
        self.send_json({"ok": True}, set_cookie=expired)

    # -- admin endpoints ---------------------------------------------------
    def api_admin_get(self) -> None:
        users = [
            {"username": u.get("username"), "role": u.get("role"), "created_at": u.get("created_at")}
            for u in auth.get_users()
        ]
        self.send_json(
            {
                "users": users,
                "invites": auth.list_invites(),
                "retention": {
                    "cleanup_enabled": STATE.settings.cleanup_enabled,
                    "ttl_hours": STATE.settings.image_ttl_hours,
                },
            }
        )

    def api_admin_post(self) -> None:
        user = self.current_user()
        body = self.read_json()
        action = str(body.get("action") or "")

        if action == "invite":
            code = auth.create_invite(user.get("username", "admin"))
            self.send_json({"code": code})
            return
        if action == "deleteUser":
            target = str(body.get("username") or "")
            if target == user.get("username"):
                self.send_json({"error": "You cannot delete your own account."}, status=400)
                return
            auth.delete_user(target)
            self.send_json({"ok": True})
            return
        if action == "revokeInvite":
            auth.revoke_invite(str(body.get("code") or ""))
            self.send_json({"ok": True})
            return
        if action == "cleanup":
            result = run_cleanup(STATE, STATE.settings.image_ttl_hours)
            self.send_json({"ok": True, **result})
            return
        self.send_json({"error": "Unknown admin action."}, status=400)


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
    parser = argparse.ArgumentParser(description="Run the Prism local web UI.")
    parser.add_argument("--app-host", default=os.environ.get("PRISM_APP_HOST", "127.0.0.1"))
    parser.add_argument("--app-port", type=int, default=int(os.environ.get("PRISM_APP_PORT", "7860")))
    parser.add_argument("--comfy-host", default=os.environ.get("PRISM_COMFY_HOST", "127.0.0.1"))
    parser.add_argument("--comfy-port", type=int, default=int(os.environ.get("PRISM_COMFY_PORT", "8188")))
    parser.add_argument("--comfy-path", default=os.environ.get("PRISM_COMFYUI_PATH") or os.environ.get("COMFYUI_PATH"))
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default=os.environ.get("PRISM_DEVICE", "auto"))
    parser.add_argument("--start-comfy", action="store_true", default=os.environ.get("PRISM_AUTO_START_COMFY") == "1")
    parser.add_argument("--open", action="store_true", default=os.environ.get("PRISM_OPEN_BROWSER") == "1")
    parser.add_argument("--server", action="store_true", default=env_bool("PRISM_SERVER", False),
                        help="Server mode: enables auth and image cleanup by default.")
    auth_group = parser.add_mutually_exclusive_group()
    auth_group.add_argument("--auth", dest="auth", action="store_true", default=None,
                            help="Require login (admin + invite codes).")
    auth_group.add_argument("--no-auth", dest="auth", action="store_false",
                            help="Disable login even in server mode.")
    parser.add_argument("--image-ttl-hours", type=float, default=float(os.environ.get("PRISM_IMAGE_TTL_HOURS", "24")))
    parser.add_argument("--no-cleanup", dest="cleanup", action="store_false", default=None,
                        help="Disable automatic image cleanup.")
    return parser.parse_args()


def main() -> None:
    global STATE
    args = parse_args()
    auth_enabled = args.auth if args.auth is not None else env_bool("PRISM_AUTH", args.server)
    cleanup_enabled = args.cleanup if args.cleanup is not None else env_bool("PRISM_CLEANUP", args.server)
    settings = Settings(
        app_host=args.app_host,
        app_port=args.app_port,
        comfy_host=args.comfy_host,
        comfy_port=args.comfy_port,
        comfy_path=resolve_comfy_path(args.comfy_path),
        device=args.device,
        auto_start_comfy=args.start_comfy,
        open_browser=args.open,
        server_mode=args.server,
        auth_enabled=auth_enabled,
        image_ttl_hours=args.image_ttl_hours,
        cleanup_enabled=cleanup_enabled,
    )
    DATA_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)
    STATE = AppState(settings)

    if settings.auth_enabled:
        auth.auto_setup_admin()

    def on_exit() -> None:
        STATE.stop_comfy()
        log_service_event("STOPPED", settings)

    atexit.register(on_exit)
    signal.signal(signal.SIGINT, send_signal)
    signal.signal(signal.SIGTERM, send_signal)
    log_service_event("STARTED", settings)
    maybe_start_comfy(STATE)

    if settings.cleanup_enabled:
        start_cleanup_thread(STATE, settings.image_ttl_hours)

    address = (settings.app_host, settings.app_port)
    httpd = ThreadingHTTPServer(address, Handler)
    url = f"http://{settings.app_host}:{settings.app_port}"
    print(f"Prism running at {url}", flush=True)
    print(f"ComfyUI: {settings.comfy_url}", flush=True)
    if settings.auth_enabled:
        needs = "setup required" if not auth.has_admin() else "login required"
        print(f"Auth: enabled ({needs})", flush=True)
    if settings.cleanup_enabled:
        print(f"Cleanup: images deleted after {settings.image_ttl_hours}h", flush=True)
    if settings.open_browser:
        webbrowser.open(url)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
