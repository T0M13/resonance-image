"""Image retention: delete generated images and job records older than a TTL.

Intended for server deployments so a public instance does not accumulate every
image forever. Enabled by default in server mode (PRISM_CLEANUP), TTL configured
by PRISM_IMAGE_TTL_HOURS (default 24). A background thread runs the sweep
periodically; run_cleanup is also exposed for the admin "clean up now" action.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from prism.settings import DATA_DIR

COMFY_OUTPUT = DATA_DIR / "comfy-output"
COMFY_INPUT = DATA_DIR / "comfy-input"
COMFY_TEMP = DATA_DIR / "comfy-temp"


def _referenced_output_files(jobs: dict) -> set[str]:
    referenced: set[str] = set()
    for job in jobs.values():
        for image in job.get("images") or []:
            name = image.get("filename")
            if name:
                referenced.add(name)
    return referenced


def _sweep_dir(directory: Path, cutoff: float, keep: set[str] | None = None) -> int:
    if not directory.exists():
        return 0
    removed = 0
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        if keep is not None and path.name in keep:
            continue
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def run_cleanup(state, ttl_hours: float) -> dict:
    """Remove expired job records and their image files. Returns counts."""
    cutoff = time.time() - ttl_hours * 3600.0

    # Drop expired job records first so the gallery stays consistent.
    removed_jobs = 0
    with state.lock:
        fresh = {}
        for job_id, job in state.jobs.items():
            if job.get("created_at", 0) < cutoff and job.get("status") in {"done", "failed", "error", None}:
                removed_jobs += 1
            else:
                fresh[job_id] = job
        state.jobs = fresh
        keep = _referenced_output_files(state.jobs)
    if removed_jobs:
        state.save_jobs()

    # Delete old output files that no live job references, plus stale uploads/temp.
    removed_files = _sweep_dir(COMFY_OUTPUT, cutoff, keep=keep)
    removed_files += _sweep_dir(COMFY_INPUT, cutoff)
    removed_files += _sweep_dir(COMFY_TEMP, cutoff)
    return {"removed_jobs": removed_jobs, "removed_files": removed_files}


def start_cleanup_thread(state, ttl_hours: float, interval_seconds: float = 900.0) -> threading.Thread:
    """Run run_cleanup immediately and then every interval in the background."""

    def loop() -> None:
        while True:
            try:
                run_cleanup(state, ttl_hours)
            except Exception:  # noqa: BLE001 - never let cleanup kill the thread
                pass
            time.sleep(interval_seconds)

    thread = threading.Thread(target=loop, name="prism-cleanup", daemon=True)
    thread.start()
    return thread
