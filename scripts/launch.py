#!/usr/bin/env python3
"""Prepare and launch the local Blender Core app from a source checkout."""

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]


def environment_python(root):
    return root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def dependency_problem(python, root):
    if not python.is_file():
        return "The local Python environment has not been created."
    try:
        result = subprocess.run(
            [str(python), "-c", "import numpy, jsonschema, filelock, fastapi, pydantic, PIL, trimesh, build123d"],
            cwd=root, capture_output=True, text=True, timeout=90,
        )
    except subprocess.TimeoutExpired:
        return "Checking the Python environment timed out."
    return None if result.returncode == 0 else "The local Python environment needs its app dependencies."


def wait_until_ready(process, base_url, token, timeout=60):
    """Authenticate against our server before opening a browser on its port."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("The app server stopped during startup. The port may already be in use.")
        try:
            request = urllib.request.Request(
                base_url + "/api/session", headers={"X-Blender-Core-Token": token},
            )
            with urllib.request.urlopen(request, timeout=1) as response:
                data = json.load(response)
            if data == {"application": "blender-core", "authenticated": True}:
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.2)
    raise RuntimeError("The app did not become ready within 60 seconds.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Create .venv and install the app's Python and JavaScript dependencies")
    parser.add_argument("--check", action="store_true", help="Check prerequisites without starting services or installing anything")
    parser.add_argument("--no-browser", action="store_true", help="Print the launch link without opening it")
    parser.add_argument("--port", type=int, default=8080, help="Local port (default: 8080)")
    args = parser.parse_args(argv)
    if args.check and args.setup:
        parser.error("Use --check or --setup separately")
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if sys.version_info < (3, 11):
        parser.error("Python 3.11 or newer is required")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        parser.error("Install Node.js with npm (Node 22 is tested), then run this command again")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    if int(version.lstrip("v").split(".")[0]) < 18:
        parser.error("Node.js 18 or newer is required; Node 22 is tested")
    python = environment_python(ROOT)
    frontend = ROOT / "frontend"
    if args.setup:
        if not python.exists():
            subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True)
        print("Installing the local app dependencies…", flush=True)
        subprocess.run([str(python), "-m", "pip", "install", "-e", ".[dashboard]"], cwd=ROOT, check=True)
        subprocess.run([npm, "ci"], cwd=frontend, check=True)
    problem = dependency_problem(python, ROOT)
    if problem or not (frontend / "node_modules" / "vite").is_dir():
        parser.error((problem or "The browser app dependencies are missing.") + " Run: python3 scripts/launch.py --setup")
    print("Python and browser app dependencies are ready. Blender is optional for the first-part example.", flush=True)
    if args.check:
        return 0
    # Always rebuild from the current source so updates cannot leave an old UI.
    print("Preparing the browser app…", flush=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)
    token = secrets.token_urlsafe(32)
    env = {**os.environ, "BLENDER_CORE_DASHBOARD_TOKEN": token, "PYTHONUNBUFFERED": "1"}
    # Server logs include the connection key: keep them outside served artifacts.
    log_path = Path(tempfile.mkdtemp(prefix="blender-core-launch-")) / "server.log"
    # The URL fragment never travels to the HTTP server; the app consumes and removes it.
    base_url = f"http://127.0.0.1:{args.port}"
    launch_url = base_url + "/#access_token=" + token
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [str(python), str(ROOT / "scripts/web_ui.py"), "--port", str(args.port)],
            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            wait_until_ready(process, base_url, token)
            print(f"Ready. Open this local connection link:\n{launch_url}", flush=True)
            print("Keep this window open. Press Ctrl+C to stop the app.", flush=True)
            if not args.no_browser:
                webbrowser.open(launch_url)
            code = process.wait()
            if code:
                raise RuntimeError(f"The app server exited with code {code}")
        except KeyboardInterrupt:
            print("\nStopping the local app.", flush=True)
        except RuntimeError as exc:
            print(f"{exc}\nStartup details: {log_path}\nTry another port with --port 8081.", file=sys.stderr)
            return 1
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"Setup could not finish: {exc}\nResolve the error above, then run the launcher again.", file=sys.stderr)
        raise SystemExit(1)
