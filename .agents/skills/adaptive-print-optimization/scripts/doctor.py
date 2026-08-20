#!/usr/bin/env python3
"""Preflight diagnostic probe for Adaptive Print Optimization toolchain."""

import argparse
import importlib
import json
import os
import shutil
import sys

REQUIRED_MODULES = [
    ("trimesh", "trimesh"),
    ("numpy", "numpy"),
    ("scipy", "scipy"),
    ("jsonschema", "jsonschema"),
    ("PIL", "Pillow"),
]

BAMBU_STUDIO_BIN = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
DEFAULT_MACHINE_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"


def check_dependencies():
    modules = {}
    missing = []
    for mod_name, label in REQUIRED_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            try:
                ver = importlib.metadata.version(label.split()[0])
            except Exception:
                ver = getattr(mod, "__version__", "installed")
            modules[mod_name] = {"installed": True, "version": str(ver)}
        except ImportError:
            modules[mod_name] = {"installed": False, "version": None}
            missing.append(label)
    return modules, missing


def check_slicer():
    bin_exists = os.path.exists(BAMBU_STUDIO_BIN)
    profile_exists = os.path.exists(DEFAULT_MACHINE_PROFILE)
    return {
        "bambu_studio_bin": BAMBU_STUDIO_BIN,
        "bin_installed": bin_exists,
        "default_profile": DEFAULT_MACHINE_PROFILE,
        "profile_installed": profile_exists,
    }


def main():
    parser = argparse.ArgumentParser(description="Preflight diagnostic probe for adaptive-print-optimization skill.")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args()

    modules, missing = check_dependencies()
    slicer = check_slicer()

    status = "PASS" if not missing and slicer["bin_installed"] else "FAIL"

    report = {
        "status": status,
        "python_version": sys.version.split()[0],
        "modules": modules,
        "slicer": slicer,
        "missing": missing
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("=== Adaptive Print Optimization — Preflight Doctor ===")
        print(f"Python Version: {sys.version.split()[0]}")
        print("\n--- Python Dependencies ---")
        for m, info in modules.items():
            st = f"INSTALLED ({info['version']})" if info["installed"] else "MISSING"
            print(f"  [{'✓' if info['installed'] else '✗'}] {m}: {st}")

        print("\n--- Slicer Environment ---")
        print(f"  [{'✓' if slicer['bin_installed'] else '✗'}] BambuStudio binary: {slicer['bambu_studio_bin']}")
        print(f"  [{'✓' if slicer['profile_installed'] else '✗'}] Default P1S profile: {slicer['default_profile']}")

        print(f"\n--- Result: {status} ---")

    sys.exit(0 if status == "PASS" else 1)


if __name__ == "__main__":
    main()
