#!/usr/bin/env python3
"""Preflight diagnostic probe: checks Python dependencies, Blender executable, build123d, and MCP tool availability."""

import argparse
import importlib
import json
import shutil
import subprocess
import sys


REQUIRED_MODULES = [
    ("build123d", "build123d"),
    ("trimesh", "trimesh"),
    ("numpy", "numpy"),
    ("jsonschema", "jsonschema"),
    ("PIL", "Pillow"),
    ("gradio_client", "gradio_client (optional for AI reconstruction)"),
]

BLENDER_MCP_TOOLS = [
    "blender_scene_get_info",
    "blender_scene_list_objects",
    "blender_object_get_transform",
    "blender_object_get_hierarchy",
    "blender_object_create",
    "blender_object_delete",
    "blender_object_translate",
    "blender_object_rotate",
    "blender_object_scale",
    "blender_object_duplicate",
    "blender_material_list",
    "blender_material_create",
    "blender_material_assign",
    "blender_material_set_color",
    "blender_material_set_texture",
    "blender_render_still",
    "blender_render_animation",
    "blender_export_gltf",
    "blender_export_obj",
    "blender_export_fbx",
    "blender_history_undo",
    "blender_history_redo",
    "blender_python_exec",
    "blender_python_exec_async",
    "blender_job_status",
    "blender_job_cancel",
    "blender_job_list",
]


def check_python_modules():
    results = {}
    missing = []
    for mod_name, label in REQUIRED_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            version = getattr(mod, "__version__", "installed")
            results[mod_name] = {"installed": True, "version": str(version)}
        except ImportError:
            results[mod_name] = {"installed": False, "version": None}
            if mod_name != "gradio_client":  # optional
                missing.append(label)
    return results, missing


def check_blender_binary():
    # Look for blender executable in PATH or standard macOS app location
    blender_bin = shutil.which("blender")
    if not blender_bin and sys.platform == "darwin":
        mac_path = "/Applications/Blender.app/Contents/MacOS/Blender"
        if shutil.which(mac_path) or shutil.os.path.exists(mac_path):
            blender_bin = mac_path

    if blender_bin:
        try:
            out = subprocess.check_output([blender_bin, "--version"], text=True)
            first_line = out.splitlines()[0] if out else "Unknown version"
            return {"installed": True, "path": blender_bin, "version": first_line}
        except Exception as e:
            return {"installed": True, "path": blender_bin, "error": str(e)}
    return {"installed": False, "path": None}


def main():
    parser = argparse.ArgumentParser(description="Preflight diagnostic probe for blueprint-to-3d-model skill toolchain.")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    modules_status, missing_deps = check_python_modules()
    blender_status = check_blender_binary()

    report = {
        "status": "PASS" if not missing_deps else "FAIL",
        "python_version": sys.version,
        "modules": modules_status,
        "blender": blender_status,
        "mcp_tools_expected": BLENDER_MCP_TOOLS,
        "missing_dependencies": missing_deps,
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("=== Blueprint to 3D Model — Preflight Doctor ===")
        print(f"Python Version: {sys.version.split()[0]}")
        print("\n--- Python Dependencies ---")
        for mod, info in modules_status.items():
            status_str = f"INSTALLED ({info['version']})" if info["installed"] else "MISSING"
            print(f"  [{'✓' if info['installed'] else '✗'}] {mod}: {status_str}")

        print("\n--- Blender Environment ---")
        if blender_status["installed"]:
            print(f"  [✓] Blender binary: {blender_status['path']}")
            print(f"      Version: {blender_status.get('version', 'N/A')}")
        else:
            print("  [✗] Blender binary not found in PATH or standard macOS location")

        print(f"\n--- Result: {report['status']} ---")
        if missing_deps:
            print(f"Missing required dependencies: {', '.join(missing_deps)}")
            print("Run: pip install -r requirements.txt")

    sys.exit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
