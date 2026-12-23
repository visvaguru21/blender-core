#!/usr/bin/env python3
"""
Root doctor for blender-core.

Checks:
- Python imports (trimesh, numpy, build123d, jsonschema)
- OpenSCAD binary
- Bambu Studio CLI + machine profile
- Blender binary (warn only)
- Writable artifacts/ and scratch/
- Bridge and studio ports (optional)

Exit codes:
- 0: all critical checks pass
- 1: one or more critical checks fail
"""

import os
import sys
import shutil
import subprocess
import argparse
from pathlib import Path

# Add src/ to path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.join(root_dir, "src")
for p in [root_dir, src_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

from blender_core.config import PROFILE, get_machine_profile_path, get_artifacts_dir, get_scratch_dir


def check_import(name: str, critical: bool = True) -> bool:
    """Try to import a Python module."""
    try:
        __import__(name)
        print(f"  [✓] {name}")
        return True
    except ImportError:
        level = "CRITICAL" if critical else "WARN"
        print(f"  [{level}] {name} not found")
        if critical:
            return False
        return True


def check_binary(name: str, critical: bool = False) -> bool:
    """Check if a binary is on PATH or standard macOS application location."""
    path = shutil.which(name)
    if not path and sys.platform == "darwin" and name.lower() == "blender":
        blender_app_bin = "/Applications/Blender.app/Contents/MacOS/Blender"
        if os.path.isfile(blender_app_bin) and os.access(blender_app_bin, os.X_OK):
            path = blender_app_bin

    if path:
        print(f"  [✓] {name} @ {path}")
        return True
    level = "CRITICAL" if critical else "WARN"
    print(f"  [{level}] {name} not on PATH")
    if critical:
        return False
    return True


def check_bambu_cli() -> bool:
    """Check Bambu Studio CLI availability and machine profile."""
    app = PROFILE["bambu_studio_app"]
    profile = get_machine_profile_path()
    ok = True

    if os.path.exists(app):
        print(f"  [✓] Bambu Studio app @ {app}")
    else:
        print(f"  [WARN] Bambu Studio app not found @ {app}")
        ok = False

    if os.path.exists(profile):
        print(f"  [✓] Machine profile @ {profile}")
    else:
        print(f"  [WARN] Machine profile not found @ {profile}")
        ok = False

    # Try standard binary names (BambuStudio on macOS, or bambu-studio)
    cli_path = None
    if sys.platform == "darwin":
        for cand in ["BambuStudio", "bambu-studio"]:
            p = os.path.join(app, "Contents", "MacOS", cand)
            if os.path.exists(p):
                cli_path = p
                break
    else:
        cli_path = shutil.which("bambu-studio") or shutil.which("BambuStudio")

    if cli_path and os.path.exists(cli_path):
        try:
            subprocess.run([cli_path, "--help"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            print(f"  [✓] Bambu Studio CLI responsive @ {cli_path}")
        except Exception as e:
            print(f"  [WARN] Bambu Studio CLI error: {e}")
            ok = False
    else:
        print(f"  [WARN] Bambu Studio CLI not found in {app}/Contents/MacOS/")
        ok = False

    return ok


def check_writable(path: str, name: str) -> bool:
    """Check if a directory is writable."""
    try:
        os.makedirs(path, exist_ok=True)
        test_file = os.path.join(path, ".doctor_test")
        with open(test_file, "w") as f:
            f.write("ok")
        os.remove(test_file)
        print(f"  [✓] {name} writable @ {path}")
        return True
    except Exception as e:
        print(f"  [CRITICAL] {name} not writable: {e}")
        return False


def check_ports(ports: list) -> bool:
    """Check if ports are free (optional)."""
    import socket
    all_free = True
    for port in ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            result = sock.connect_ex(('127.0.0.1', port))
            if result == 0:
                print(f"  [INFO] Port {port} is in use")
            else:
                print(f"  [✓] Port {port} is free")
        except Exception as e:
            print(f"  [WARN] Port {port} check error: {e}")
        finally:
            sock.close()
    return all_free


def main():
    parser = argparse.ArgumentParser(description="blender-core environment doctor")
    parser.add_argument("--json", action="store_true", help="Output JSON (not implemented yet)")
    parser.add_argument("--ports", type=int, nargs="*", default=[8765, 8766], help="Ports to check")
    args = parser.parse_args()

    print("==================================================")
    print("blender-core doctor")
    print(f"Workspace root: {PROFILE['workspace_root']}")
    print("==================================================")

    ok = True

    print("\nPython imports:")
    ok &= check_import("trimesh", critical=True)
    ok &= check_import("numpy", critical=True)
    ok &= check_import("build123d", critical=False)
    ok &= check_import("jsonschema", critical=False)

    print("\nBinaries:")
    ok &= check_binary("openscad", critical=False)
    ok &= check_binary("blender", critical=False)

    print("\nBambu Studio (optional):")
    check_bambu_cli()

    print("\nSmart Remesh (Remeshing & Topology Engine):")
    ok &= check_smart_remesh()

    print("\nDirectories:")
    ok &= check_writable(get_artifacts_dir(), "artifacts")
    ok &= check_writable(get_scratch_dir(), "scratch")

    print("\nPorts (optional):")
    check_ports(args.ports)

    print("\n==================================================")
    if ok:
        print("Result: OK (all critical checks pass)")
        sys.exit(0)
    else:
        print("Result: FAIL (one or more critical checks failed)")
        sys.exit(1)


def check_smart_remesh() -> bool:
    """Check if Smart Remesh extension and Instant Meshes binary are installed and ready."""
    home = Path.home()
    # Search common Blender user scripts / extensions paths
    candidates = []
    if sys.platform == "darwin":
        blender_sup = home / "Library" / "Application Support" / "Blender"
        if blender_sup.is_dir():
            for vdir in blender_sup.glob("*/extensions/*/smart_remesh"):
                candidates.append(vdir)
    else:
        appdata = os.environ.get("APPDATA")
        if appdata:
            blender_sup = Path(appdata) / "Blender Foundation" / "Blender"
            if blender_sup.is_dir():
                for vdir in blender_sup.glob("*/extensions/*/smart_remesh"):
                    candidates.append(vdir)

    ext_path = candidates[0] if candidates else None
    if not ext_path or not ext_path.is_dir():
        print("  [WARN] Smart Remesh extension not found in Blender extensions directory")
        return True

    print(f"  [✓] Smart Remesh extension @ {ext_path}")

    # Check Instant Meshes engine
    bin_name = "Instant Meshes.exe" if os.name == "nt" else "Instant Meshes"
    im_bin = ext_path / "bin" / bin_name
    if not im_bin.is_file():
        print(f"  [WARN] Instant Meshes binary not found @ {im_bin}")
        return True

    if not os.access(im_bin, os.X_OK):
        print(f"  [WARN] Instant Meshes binary is not executable @ {im_bin}")
        return True

    print(f"  [✓] Organic Engine (Instant Meshes) ready @ {im_bin}")
    return True


if __name__ == "__main__":
    main()
