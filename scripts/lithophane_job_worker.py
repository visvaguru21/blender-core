#!/usr/bin/env python3
"""Run one local lithophane job in a cancelable process group."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import sys
import threading


def _write_status(path: Path, **changes):
    from blender_core.lithophane.jobs import update_job_status
    update_job_status(path, **changes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--job-id", required=True)
    args = parser.parse_args()
    root = Path(args.repo_root).resolve()
    sys.path.insert(0, str(root / "src"))
    from blender_core.runtime.web_api import generate_lithophane_job

    if not (args.job_id.startswith("litho_") and len(args.job_id) == 22 and
            all(c in "0123456789abcdef" for c in args.job_id[6:])):
        raise ValueError("Invalid job ID")
    directory = root / "artifacts" / args.job_id
    request = json.loads((directory / "request.json").read_text(encoding="utf-8"))
    status_path = directory / "job.json"
    done = threading.Event()

    def stop_worker(_signum, _frame):
        # Unwind any interrupted write before acquiring the status lock again.
        raise SystemExit(143)

    signal.signal(signal.SIGTERM, stop_worker)

    def watchdog():
        while not done.wait(2):
            if (directory / "cancel.request").exists():
                os.killpg(os.getpgrp(), signal.SIGTERM)
                return
            _write_status(status_path)

    watcher = threading.Thread(target=watchdog, daemon=True)
    watcher.start()
    try:
        _write_status(status_path, status="RUNNING", stage="validating")
        generate_lithophane_job(
            (directory / "request_image.bin").read_bytes(), request["spec"], root,
            run_blender=bool(request["run_blender"]), task_id=args.job_id,
            allow_experimental_shapes=bool(request.get("allow_experimental_shapes", False)),
            on_stage=lambda stage: _write_status(status_path, status="RUNNING", stage=stage),
        )
        if (directory / "cancel.request").exists():
            _write_status(status_path, status="CANCELED", stage="canceled")
            return
        _write_status(status_path, status="COMPLETED", stage="completed")
    except SystemExit:
        done.set()
        watcher.join(timeout=3)
        _write_status(status_path, status="CANCELED", stage="canceled")
        raise
    except Exception as exc:
        _write_status(status_path, status="FAILED", stage="failed", error=str(exc)[:1000])
        raise
    finally:
        done.set()
        watcher.join(timeout=3)


if __name__ == "__main__":
    main()
