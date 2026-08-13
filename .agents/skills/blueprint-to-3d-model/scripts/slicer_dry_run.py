#!/usr/bin/env python3
"""Performs headless BambuStudio CLI G-code slicing dry-runs to measure exact print duration, layer height, and bed fit for Bambu Lab P1S."""

import argparse
import json
import os
import subprocess
import sys


BAMBU_STUDIO_BIN = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
DEFAULT_MACHINE_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
DEFAULT_PROCESS_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/process/0.20mm Standard @BBL X1C.json"
DEFAULT_FILAMENT_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/Bambu PLA Basic @BBL P1S 0.4 nozzle.json"


def run_slicer_dry_run(mesh_path, outdir=None):
    if not os.path.exists(BAMBU_STUDIO_BIN):
        return {
            "status": "SKIP",
            "reason": f"BambuStudio binary not found at {BAMBU_STUDIO_BIN}"
        }

    if not os.path.exists(mesh_path):
        return {
            "status": "FAIL",
            "reason": f"Input mesh file not found at {mesh_path}"
        }

    if not outdir:
        outdir = os.path.join(os.path.dirname(os.path.abspath(mesh_path)), "slice_out")

    os.makedirs(outdir, exist_ok=True)

    cmd = [
        BAMBU_STUDIO_BIN,
        "--slice", "0",
        "--outputdir", outdir,
        "--export-slicedata", outdir,
        "--load-settings", f"{DEFAULT_MACHINE_PROFILE};{DEFAULT_PROCESS_PROFILE}",
        "--load-filaments", DEFAULT_FILAMENT_PROFILE,
        mesh_path
    ]

    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        result_json_path = os.path.join(outdir, "result.json")

        if proc.returncode == 0 and os.path.exists(result_json_path):
            with open(result_json_path, "r", encoding="utf-8") as f:
                slice_data = json.load(f)

            error_str = slice_data.get("error_string", "Success.")
            if error_str == "Success." and slice_data.get("sliced_plates"):
                plate = slice_data["sliced_plates"][0]
                total_seconds = plate.get("total_predication", plate.get("main_predication", 0))
                mins = int(total_seconds // 60)
                secs = int(total_seconds % 60)

                bbox = plate.get("objects", [{}])[0].get("bbox", {})
                w, d, h = bbox.get("width", 0), bbox.get("depth", 0), bbox.get("height", 0)

                return {
                    "status": "PASS",
                    "printer": "Bambu Lab P1S (0.4mm nozzle)",
                    "estimated_print_time": f"{mins}m {secs}s ({round(total_seconds / 60.0, 1)} mins)",
                    "print_time_seconds": round(total_seconds, 2),
                    "layer_height_mm": slice_data.get("layer_height"),
                    "bounding_box_mm": [w, d, h],
                    "triangle_count": plate.get("triangle_count"),
                    "gcode_file": os.path.join(outdir, "plate_1.gcode"),
                    "result_json": result_json_path
                }
            else:
                return {
                    "status": "FAIL",
                    "reason": f"Slicing error: {error_str}",
                    "warning": slice_data.get("warning_message", "")
                }
        else:
            return {
                "status": "FAIL",
                "return_code": proc.returncode,
                "stderr": proc.stderr,
                "stdout": proc.stdout
            }
    except Exception as e:
        return {
            "status": "FAIL",
            "error": str(e)
        }


def main():
    parser = argparse.ArgumentParser(description="Perform BambuStudio CLI G-code slicing dry-run for Bambu Lab P1S.")
    parser.add_argument("mesh_path", help="Path to input STL or 3MF file")
    parser.add_argument("--outdir", help="Output directory for G-code and slice result JSON", default=None)
    args = parser.parse_args()

    result = run_slicer_dry_run(args.mesh_path, args.outdir)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result.get("status") in ["PASS", "SKIP"] else 1)


if __name__ == "__main__":
    main()
