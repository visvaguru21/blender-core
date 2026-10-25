"""Bounded, local Bambu Studio CLI audit with user-supplied full profiles."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import plistlib
import subprocess
import zipfile


BAMBU_APP = Path("/Applications/BambuStudio.app")
BAMBU_EXECUTABLE = BAMBU_APP / "Contents/MacOS/BambuStudio"
MAX_PROFILE_BYTES = 1024 * 1024


def _profile_bytes(value: object, name: str) -> bytes:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a full slicer profile JSON object")
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(data) > MAX_PROFILE_BYTES:
        raise ValueError(f"{name} exceeds the 1 MiB profile limit")
    return data


def verify_bambu_slice(stl_path: Path, output_dir: Path, profiles: dict) -> dict:
    """Slice locally without sending G-code anywhere; preserve an audit report."""
    if not BAMBU_EXECUTABLE.is_file():
        raise ValueError("Bambu Studio is not installed at the supported application path")
    if not isinstance(profiles, dict) or set(profiles) != {"machine", "process", "filament"}:
        raise ValueError("Provide full machine, process and filament JSON profiles")
    stl_path = Path(stl_path).resolve()
    if not stl_path.is_file() or stl_path.suffix.lower() != ".stl":
        raise ValueError("Checked STL is unavailable")
    stl_hash = sha256()
    with stl_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            stl_hash.update(chunk)
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    saved = {}
    for name, profile in profiles.items():
        data = _profile_bytes(profile, name)
        path = output_dir / f"{name}.json"
        path.write_bytes(data)
        saved[name] = {"path": str(path), "sha256": sha256(data).hexdigest()}
    output = output_dir / "sliced-review.3mf"
    command = [
        str(BAMBU_EXECUTABLE), "--load-settings",
        f"{saved['machine']['path']};{saved['process']['path']}",
        "--load-filaments", saved["filament"]["path"],
        "--slice", "0", "--debug", "2", "--export-3mf", str(output), str(stl_path),
    ]
    version = "unavailable"
    plist = BAMBU_APP / "Contents/Info.plist"
    if plist.is_file():
        with plist.open("rb") as stream:
            version = str(plistlib.load(stream).get("CFBundleShortVersionString", "unavailable"))
    try:
        result = subprocess.run(command, cwd=output_dir, capture_output=True, text=True, timeout=240, check=False)
        stdout = result.stdout[-10000:]
        stderr = result.stderr[-10000:]
        code = result.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or b"").decode("utf-8", "replace")[-10000:] if isinstance(exc.stdout, bytes) else (exc.stdout or "")[-10000:]
        stderr = (exc.stderr or b"").decode("utf-8", "replace")[-10000:] if isinstance(exc.stderr, bytes) else (exc.stderr or "")[-10000:]
        code = None
    toolpaths = []
    if output.is_file() and zipfile.is_zipfile(output):
        with zipfile.ZipFile(output) as archive:
            toolpaths = [entry.filename for entry in archive.infolist() if entry.filename.lower().endswith(".gcode")]
    report = {
        "adapter": "bambu_studio_cli_v1",
        "slicer_version": version,
        "input_stl": str(stl_path),
        "input_stl_sha256": stl_hash.hexdigest(),
        "profiles": saved,
        "command_args": command,
        "exit_code": code,
        "stdout_tail": stdout,
        "stderr_tail": stderr,
        "sliced_3mf": str(output) if output.is_file() else None,
        "embedded_toolpaths": toolpaths,
        "cli_slice_gate": "PASS" if code == 0 and toolpaths else "FAIL",
        "section_and_solid_fill_gate": "BLOCKED",
        "note": "Toolpath presence is not proof of solid image-bearing sections; inspect layers in Bambu Studio",
    }
    (output_dir / "slicer_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
