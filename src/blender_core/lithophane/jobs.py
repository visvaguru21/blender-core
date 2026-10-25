"""Bounded local process jobs for the lithophane editor."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import signal
import shutil
import subprocess
import sys
import threading
from typing import Any

from filelock import FileLock

from .spec import LithophaneSpec


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json(path: Path, value: dict[str, Any]) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2), encoding="utf-8")
    os.replace(temp, path)


def update_job_status(path: Path, **changes) -> None:
    """Serialize worker heartbeats with server status transitions across processes."""
    with FileLock(str(path) + ".lock"):
        state = json.loads(path.read_text(encoding="utf-8"))
        if state["status"] in {"CANCELED", "INTERRUPTED", "COMPLETED", "FAILED"}:
            return
        if state["status"] == "CANCELING" and changes.get("status") not in {None, "CANCELED"}:
            return
        state.update(changes)
        state["updated_at"] = _now()
        _write_json(path, state)


class LithophaneJobManager:
    """Own at most two child process groups and their task-local status files."""

    def __init__(self, repo_root: Path, max_active: int = 2):
        self.repo_root = Path(repo_root).resolve()
        self.max_active = max_active
        self._processes: dict[str, subprocess.Popen] = {}
        self._lock = threading.RLock()

    def _directory(self, job_id: str) -> Path:
        if not (job_id.startswith("litho_") and len(job_id) == 22 and
                all(c in "0123456789abcdef" for c in job_id[6:])):
            raise ValueError("Invalid lithophane job ID")
        return self.repo_root / "artifacts" / job_id

    def start(self, image_data: str, spec_dict: dict[str, Any], *, run_blender: bool = True,
              allow_experimental_shapes: bool = False) -> dict[str, Any]:
        if not isinstance(image_data, str) or not image_data.startswith("data:image/") or ";base64," not in image_data:
            raise ValueError("A PNG, JPEG, or WebP image data URL is required")
        try:
            raw = base64.b64decode(image_data.split(";base64,", 1)[1], validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Image data URL contains invalid base64 data") from exc
        if not raw or len(raw) > 24 * 1024 * 1024:
            raise ValueError("Source image must be between 1 byte and 24 MiB")
        spec = LithophaneSpec.from_dict(spec_dict)

        with self._lock:
            self._reap()
            active_ids = set(self._processes)
            for path in (self.repo_root / "artifacts").glob("litho_*/job.json"):
                state = self.get(path.parent.name)
                if state and state["status"] in {"QUEUED", "RUNNING", "CANCELING"}:
                    active_ids.add(path.parent.name)
            if len(active_ids) >= self.max_active:
                raise RuntimeError("Two lithophane jobs are already running; retry when one finishes")
            job_id = "litho_" + secrets.token_hex(8)
            directory = self._directory(job_id)
            directory.mkdir(parents=True, exist_ok=False)
            (directory / "request_image.bin").write_bytes(raw)
            _write_json(directory / "request.json", {
                "spec": spec.to_dict(), "run_blender": run_blender,
                "allow_experimental_shapes": allow_experimental_shapes,
            })
            status = {
                "job_id": job_id, "project_revision": "rev1",
                "engine_version": spec.algorithm_version, "status": "QUEUED",
                "stage": "queued", "created_at": _now(), "updated_at": _now(),
            }
            _write_json(directory / "job.json", status)
            stdout = open(directory / "worker.log", "wb")
            try:
                worker = self.repo_root / "scripts" / "lithophane_job_worker.py"
                process = subprocess.Popen(
                    [sys.executable, str(worker), "--repo-root", str(self.repo_root), "--job-id", job_id],
                    cwd=self.repo_root, stdout=stdout, stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                self._processes[job_id] = process
            except Exception:
                status.update(status="FAILED", stage="launch", error="Worker could not start", updated_at=_now())
                _write_json(directory / "job.json", status)
                raise
            finally:
                stdout.close()
            return status

    def _reap(self) -> None:
        for job_id, process in list(self._processes.items()):
            if process.poll() is not None:
                del self._processes[job_id]

    def get(self, job_id: str) -> dict[str, Any] | None:
        directory = self._directory(job_id)
        path = directory / "job.json"
        if not path.is_file():
            return None
        with self._lock, FileLock(str(path) + ".lock"):
            state = json.loads(path.read_text(encoding="utf-8"))
            process = self._processes.get(job_id)
            if state["status"] in {"QUEUED", "RUNNING", "CANCELING"}:
                heartbeat = datetime.fromisoformat(state["updated_at"])
                stale = (datetime.now(timezone.utc) - heartbeat).total_seconds() > 30
                exited = process is not None and process.poll() is not None
                if exited or (process is None and stale):
                    state.update(status="INTERRUPTED", stage="interrupted", updated_at=_now(),
                                 error="The worker stopped updating before publishing a result; start a new job")
                    _write_json(path, state)
                    self._reap()
            if state["status"] == "COMPLETED":
                result = directory / "state.json"
                if result.is_file():
                    state["result"] = json.loads(result.read_text(encoding="utf-8"))
                else:
                    state.update(status="INTERRUPTED", stage="missing_result", updated_at=_now(),
                                 error="The worker reported completion without a result file")
                    _write_json(path, state)
            return state

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            state = self.get(job_id)
            if state is None or state["status"] not in {"QUEUED", "RUNNING", "CANCELING"}:
                return state
            process = self._processes.get(job_id)
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=2)
                self._processes.pop(job_id, None)
                status = "CANCELED"
                stage = "canceled"
            else:
                # A worker can survive a web-server restart. Its watchdog
                # observes this task-local flag without trusting a reused PID.
                path = self._directory(job_id) / "job.json"
                with FileLock(str(path) + ".lock"):
                    state = json.loads(path.read_text(encoding="utf-8"))
                    if state["status"] not in {"QUEUED", "RUNNING", "CANCELING"}:
                        return state
                    (path.parent / "cancel.request").write_text(_now(), encoding="utf-8")
                    state.update(status="CANCELING", stage="canceling", updated_at=_now())
                    _write_json(path, state)
                    return state
            state.pop("result", None)
            state.update(status=status, stage=stage, updated_at=_now())
            _write_json(self._directory(job_id) / "job.json", state)
            return state

    def delete(self, job_id: str) -> bool:
        with self._lock:
            directory = self._directory(job_id)
            if not (directory / "job.json").is_file():
                return False
            process = self._processes.get(job_id)
            state = self.get(job_id)
            if state is not None and state["status"] in {"QUEUED", "RUNNING", "CANCELING"}:
                raise ValueError("Cancel the running job before deleting its local files")
            shutil.rmtree(directory)
            self._processes.pop(job_id, None)
            return True
