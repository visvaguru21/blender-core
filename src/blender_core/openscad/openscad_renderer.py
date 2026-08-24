import shutil
"""
OpenSCAD CLI Renderer
Wraps the OpenSCAD command-line interface for headless STL generation
from .scad files with parameter overrides.
"""

import os
import subprocess
import time
import json
from typing import Dict, Any, Optional, List


# --- Configuration ---
# Try common macOS install locations
_OPENSCAD_PATHS = [
    "/opt/homebrew/bin/openscad",
    "/usr/local/bin/openscad",
    "/Applications/OpenSCAD-2021.01.app/Contents/MacOS/OpenSCAD",
    "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
]
OPENSCAD_CLI = next((p for p in _OPENSCAD_PATHS if os.path.isfile(p)), _OPENSCAD_PATHS[0])
DEFAULT_OUTPUT_DIR = "/tmp/openscad_renders"
DEFAULT_TIMEOUT = 120  # seconds


def check_openscad_installed() -> bool:
    """Check if OpenSCAD CLI is available."""
    return shutil.which(OPENSCAD_CLI) is not None


def get_openscad_version() -> Optional[str]:
    """Get the installed OpenSCAD version string."""
    if not check_openscad_installed():
        return None
    try:
        result = subprocess.run(
            [OPENSCAD_CLI, "--version"],
            capture_output=True, text=True, timeout=10
        )
        # OpenSCAD prints version to stderr
        version_text = result.stderr.strip() or result.stdout.strip()
        return version_text
    except Exception:
        return None


def build_cli_args(
    scad_path: str,
    output_path: str,
    params: Optional[Dict[str, Any]] = None,
    export_format: str = "binstl",
    backend: Optional[str] = None,
    enable_experiments: Optional[str] = "all",
) -> List[str]:
    """
    Build the OpenSCAD CLI command arguments.

    Args:
        scad_path: Path to the .scad input file.
        output_path: Path for the output file (.stl, .3mf, .png, etc.).
        params: Dictionary of parameter overrides.
        export_format: Export format (binstl, asciistl, 3mf, etc.).
        backend: Render backend (manifold, cgal, etc.).
        enable_experiments: Enable experimental features ('all', or specific name).

    Returns:
        List of command-line arguments.
    """
    cmd = [OPENSCAD_CLI, "-o", output_path]

    if export_format:
        cmd.extend(["--export-format", export_format])

    if backend:
        cmd.extend(["--backend", backend])

    if enable_experiments:
        cmd.extend(["--enable", enable_experiments])

    # Add parameter overrides via -D flags
    if params:
        for key, value in params.items():
            if isinstance(value, str):
                # Strings need escaped quotes for OpenSCAD
                cmd.extend(["-D", f'{key}="{value}"'])
            elif isinstance(value, bool):
                cmd.extend(["-D", f'{key}={"true" if value else "false"}'])
            else:
                cmd.extend(["-D", f'{key}={value}'])

    cmd.append(scad_path)
    return cmd


def _prepare_output_path(scad_path: str, output_path: Optional[str]) -> str:
    """Generate default output path and ensure directory exists."""
    if output_path is None:
        os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)
        base_name = os.path.splitext(os.path.basename(scad_path))[0]
        output_path = os.path.join(DEFAULT_OUTPUT_DIR, f"{base_name}.stl")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    return output_path


def _verify_output_file(output_path: str, result: Dict[str, Any]) -> None:
    """Verify output file was created and populate result dict."""
    if os.path.isfile(output_path):
        file_size = os.path.getsize(output_path)
        result["status"] = "success"
        result["output_path"] = output_path
        result["file_size_bytes"] = file_size
        result["file_size_mb"] = round(file_size / (1024 * 1024), 3)

        if file_size < 100:
            result["warnings"].append(
                "Output file is very small — the model may be empty or degenerate."
            )
    else:
        result["errors"].append("OpenSCAD completed but output file was not created.")


def _execute_render_subprocess(cmd: List[str], timeout: int, result: Dict[str, Any], output_path: str) -> None:
    """Execute OpenSCAD subprocess, handle output/errors, and populate result dict."""
    start_time = time.time()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        elapsed = time.time() - start_time
        result["render_time_s"] = round(elapsed, 2)

        # Parse output
        stderr = proc.stderr.strip()

        # Check for warnings in stderr (OpenSCAD logs to stderr)
        if stderr:
            for line in stderr.split('\n'):
                line = line.strip()
                if not line:
                    continue
                if 'WARNING' in line.upper():
                    result["warnings"].append(line)
                elif 'ERROR' in line.upper() or 'TRACE' in line.upper():
                    result["errors"].append(line)

        if proc.returncode != 0:
            result["errors"].append(f"OpenSCAD exited with code {proc.returncode}")
            if stderr:
                result["errors"].append(stderr)
            return

        _verify_output_file(output_path, result)

    except subprocess.TimeoutExpired:
        elapsed = time.time() - start_time
        result["render_time_s"] = round(elapsed, 2)
        result["errors"].append(
            f"Render timed out after {timeout}s. "
            "Try simplifying the model or increasing the timeout."
        )

    except Exception as e:
        result["errors"].append(f"Unexpected error: {str(e)}")


def render_stl(
    scad_path: str,
    output_path: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    timeout: int = DEFAULT_TIMEOUT,
    export_format: str = "binstl",
    backend: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Render a .scad file to STL using OpenSCAD CLI.

    Args:
        scad_path: Path to the .scad file.
        output_path: Where to write the STL. Auto-generated if None.
        params: Parameter overrides dictionary.
        timeout: Max render time in seconds.
        export_format: STL export format.
        backend: Render backend.

    Returns:
        Dict with status, output_path, render_time, file_size, warnings, errors.
    """
    result = {
        "status": "error",
        "output_path": None,
        "render_time_s": 0,
        "file_size_bytes": 0,
        "file_size_mb": 0,
        "warnings": [],
        "errors": [],
        "command": "",
    }

    # Validate OpenSCAD installation
    if not check_openscad_installed():
        result["errors"].append(
            f"OpenSCAD not found at {OPENSCAD_CLI}. "
            "Install from https://openscad.org/downloads.html"
        )
        return result

    # Validate input file
    if not os.path.isfile(scad_path):
        result["errors"].append(f"Input file not found: {scad_path}")
        return result

    output_path = _prepare_output_path(scad_path, output_path)

    # Build command
    cmd = build_cli_args(scad_path, output_path, params, export_format, backend)
    result["command"] = " ".join(cmd)

    _execute_render_subprocess(cmd, timeout, result, output_path)

    return result


def render_preview(
    scad_path: str,
    output_path: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    image_size: str = "800,600",
    timeout: int = 60,
) -> Dict[str, Any]:
    """
    Render a .scad file to a PNG preview image.

    Args:
        scad_path: Path to the .scad file.
        output_path: Where to write the PNG. Auto-generated if None.
        params: Parameter overrides.
        image_size: Image dimensions as 'width,height'.
        timeout: Max render time in seconds.

    Returns:
        Dict with status and output_path.
    """
    if output_path is None:
        os.makedirs(DEFAULT_OUTPUT_DIR, exist_ok=True)
        base_name = os.path.splitext(os.path.basename(scad_path))[0]
        output_path = os.path.join(DEFAULT_OUTPUT_DIR, f"{base_name}_preview.png")

    cmd = [OPENSCAD_CLI, "-o", output_path, "--imgsize", image_size]

    if params:
        for key, value in params.items():
            if isinstance(value, str):
                cmd.extend(["-D", f'{key}="{value}"'])
            elif isinstance(value, bool):
                cmd.extend(["-D", f'{key}={"true" if value else "false"}'])
            else:
                cmd.extend(["-D", f'{key}={value}'])

    cmd.append(scad_path)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if os.path.isfile(output_path):
            return {"status": "success", "output_path": output_path}
        else:
            return {"status": "error", "errors": [proc.stderr.strip()]}
    except subprocess.TimeoutExpired:
        return {"status": "error", "errors": [f"Preview render timed out after {timeout}s"]}
    except Exception as e:
        return {"status": "error", "errors": [str(e)]}


def render_batch(
    scad_path: str,
    variations: List[Dict[str, Any]],
    output_dir: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> List[Dict[str, Any]]:
    """
    Render multiple parameter variations of the same .scad file.

    Args:
        scad_path: Path to the .scad template.
        variations: List of dicts, each containing 'name' and 'params'.
        output_dir: Directory for output files.
        timeout: Max render time per variation.

    Returns:
        List of render results.
    """
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    results = []
    for var in variations:
        var_name = var.get("name", f"variation_{len(results)}")
        var_params = var.get("params", {})
        output_path = os.path.join(output_dir, f"{var_name}.stl")

        result = render_stl(
            scad_path=scad_path,
            output_path=output_path,
            params=var_params,
            timeout=timeout,
        )
        result["variation_name"] = var_name
        result["variation_params"] = var_params
        results.append(result)

    return results


def save_scad_from_code(code: str, output_dir: Optional[str] = None, name: str = "template") -> str:
    """
    Save raw .scad code string to a file.

    Args:
        code: OpenSCAD source code string.
        output_dir: Directory to save to. Uses DEFAULT_OUTPUT_DIR if None.
        name: Base filename (without extension).

    Returns:
        Path to the saved .scad file.
    """
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    scad_path = os.path.join(output_dir, f"{name}.scad")
    with open(scad_path, 'w') as f:
        f.write(code)

    return scad_path


# --- CLI Entry Point ---
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python openscad_renderer.py <path_to_scad> [--params '{\"key\": val}'] [-o output.stl]")
        print("\nChecking OpenSCAD installation...")
        version = get_openscad_version()
        if version:
            print(f"  ✅ OpenSCAD found: {version}")
        else:
            print(f"  ❌ OpenSCAD not found at {OPENSCAD_CLI}")
        sys.exit(0)

    scad_file = sys.argv[1]
    params = None
    output = None

    # Parse CLI args
    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == "--params" and i + 1 < len(sys.argv):
            params = json.loads(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == "-o" and i + 1 < len(sys.argv):
            output = sys.argv[i + 1]
            i += 2
        else:
            i += 1

    result = render_stl(scad_file, output_path=output, params=params)
    print(json.dumps(result, indent=2))
