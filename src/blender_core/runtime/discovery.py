"""Local, machine-readable capability discovery for CAD task setup."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import os
import shutil
import socket
import subprocess
import sys
from typing import Any, Dict, Iterable, Optional, Tuple

from blender_core.mcp.bridge_protocol import (
    BRIDGE_HOST,
    BRIDGE_PORT,
    BRIDGE_PROTOCOL,
    BridgeClient,
    BridgeError,
)


DEFAULT_SERVICES = {
    "blender_bridge": (BRIDGE_HOST, BRIDGE_PORT),
    "reference_bridge": ("127.0.0.1", 8765),
    "paramacraft_studio": ("127.0.0.1", 8766),
    "optimizer_api": ("127.0.0.1", 8080),
}

DEFAULT_BINARIES = {
    "openscad": ("openscad", "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"),
    "blender": ("blender", "/Applications/Blender.app/Contents/MacOS/Blender"),
    "bambu_studio": (
        "BambuStudio",
        "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
    ),
}

DEFAULT_PYTHON_PACKAGES = (
    "build123d",
    "trimesh",
    "jsonschema",
    "pydantic",
    "fastapi",
    "numpy",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _first_line(value: str) -> str:
    return next((line.strip() for line in value.splitlines() if line.strip()), "")


def _binary_path(candidates: Iterable[str]) -> Optional[str]:
    for candidate in candidates:
        if os.path.isabs(candidate):
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
        else:
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
    return None


def _binary_fact(candidates: Iterable[str]) -> Dict[str, Any]:
    path = _binary_path(candidates)
    result: Dict[str, Any] = {"available": bool(path), "path": path, "version": None}
    if not path:
        return result
    try:
        process = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        result["version"] = _first_line(process.stdout or process.stderr)
        result["version_exit_code"] = process.returncode
    except (OSError, subprocess.SubprocessError) as error:
        result["version_error"] = str(error)
    return result


def _service_fact(host: str, port: int) -> Dict[str, Any]:
    available = False
    try:
        with socket.create_connection((host, port), timeout=0.25):
            available = True
    except OSError:
        pass
    return {"host": host, "port": port, "available": available}


def _blender_bridge_fact(host: str, port: int) -> Dict[str, Any]:
    fact: Dict[str, Any] = {
        "host": host,
        "port": port,
        "available": False,
        "protocol": BRIDGE_PROTOCOL,
    }
    client = BridgeClient(
        host=host,
        port=port,
        connect_timeout=0.25,
        request_timeout=0.5,
    )
    try:
        reply = client.call("ping")
        fact["available"] = reply == "pong"
        if reply != "pong":
            fact["error"] = "Bridge handshake returned an unexpected response"
    except BridgeError as error:
        fact["error"] = str(error)
    finally:
        client.close()
    return fact


def _repository_revision(repo_root: Path) -> Optional[str]:
    try:
        process = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except OSError:
        return None
    return process.stdout.strip() if process.returncode == 0 else None


def discover_capabilities(
    repo_root: Path,
    binaries: Optional[Dict[str, Iterable[str]]] = None,
    services: Optional[Dict[str, Tuple[str, int]]] = None,
    python_packages: Iterable[str] = DEFAULT_PYTHON_PACKAGES,
) -> Dict[str, Any]:
    """Discover only local facts; no remote service is contacted.

    Call this before selecting a backend.  The returned dictionary is intended
    to be written unchanged as a task capability snapshot.
    """
    repo_root = Path(repo_root).resolve()
    binary_candidates = binaries or DEFAULT_BINARIES
    service_candidates = services or DEFAULT_SERVICES
    return {
        "schema_version": "1.0",
        "captured_at": _utc_now(),
        "repository_root": str(repo_root),
        "repository_revision": _repository_revision(repo_root),
        "python": {"executable": sys.executable, "version": sys.version.split()[0]},
        "binaries": {
            name: _binary_fact(candidates)
            for name, candidates in binary_candidates.items()
        },
        "python_packages": {
            name: {"available": importlib.util.find_spec(name) is not None}
            for name in python_packages
        },
        "services": {
            name: (
                _blender_bridge_fact(host, port)
                if name == "blender_bridge"
                else _service_fact(host, port)
            )
            for name, (host, port) in service_candidates.items()
        },
    }
