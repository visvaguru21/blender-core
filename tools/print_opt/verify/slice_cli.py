"""BambuStudio Headless CLI Slicing Runner & Metrics Parser.

Executes headless G-code slicing runs via BambuStudio CLI and parses
exact print duration, filament mass/length, feature breakdowns, and layer stats.
"""

import os
import json
import subprocess
import shutil
from typing import Dict, Any, Optional

BAMBU_STUDIO_BIN = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
DEFAULT_MACHINE_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
DEFAULT_PROCESS_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/process/0.20mm Standard @BBL X1C.json"
DEFAULT_FILAMENT_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/Bambu PLA Basic @BBL P1S 0.4 nozzle.json"


def run_headless_slice(
    project_3mf_path: str,
    output_dir: Optional[str] = None,
    load_defaults: bool = False,
    timeout_sec: int = 120
) -> Dict[str, Any]:
    """Slices a 3MF or STL project headlessly and extracts metrics from result.json and G-code.

    :param project_3mf_path: Path to .3mf project file
    :param output_dir: Directory where G-code and result.json will be emitted
    :param load_defaults: If True, passes default P1S machine/process profiles via CLI
    :param timeout_sec: Subprocess execution timeout
    :return: Slicing metrics dictionary
    """
    if not os.path.exists(project_3mf_path):
        return {
            "status": "FAIL",
            "error": f"Input file not found: {project_3mf_path}"
        }

    if not os.path.exists(BAMBU_STUDIO_BIN):
        return {
            "status": "SKIP",
            "reason": f"BambuStudio binary not found at {BAMBU_STUDIO_BIN}"
        }

    if not output_dir:
        output_dir = os.path.join(os.path.dirname(os.path.abspath(project_3mf_path)), "slice_out")

    os.makedirs(output_dir, exist_ok=True)
    # Clean any stale slice outputs
    for stale_file in ["result.json", "plate_1.gcode"]:
        stale_path = os.path.join(output_dir, stale_file)
        if os.path.exists(stale_path):
            try:
                os.remove(stale_path)
            except Exception:
                pass

    import tempfile
    sandbox_datadir = os.path.join(tempfile.gettempdir(), "bambu_headless_datadir")
    os.makedirs(sandbox_datadir, exist_ok=True)

    cmd = [
        BAMBU_STUDIO_BIN,
        "--datadir", sandbox_datadir,
        "--slice", "0",
        "--outputdir", output_dir,
        "--export-slicedata", output_dir,
    ]

    if load_defaults:
        cmd.extend([
            "--load-settings", DEFAULT_MACHINE_PROFILE,
            "--load-settings", DEFAULT_PROCESS_PROFILE,
            "--load-filaments", DEFAULT_FILAMENT_PROFILE,
        ])

    cmd.append(project_3mf_path)

    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout_sec)
        result_json_path = os.path.join(output_dir, "result.json")
        gcode_path = os.path.join(output_dir, "plate_1.gcode")

        if os.path.exists(result_json_path):
            with open(result_json_path, "r", encoding="utf-8") as f:
                slice_data = json.load(f)

            if "sliced_plates" in slice_data and len(slice_data["sliced_plates"]) > 0:
                plate = slice_data["sliced_plates"][0]
                total_sec = float(plate.get("total_predication", plate.get("main_predication", 0.0)))
                feature_times = plate.get("feature_type_times", {})
                
                # Parse G-code headers for filament length, volume, weight
                gcode_metrics = _parse_gcode_header(gcode_path)

                mins = int(total_sec // 60)
                secs = int(total_sec % 60)

                return {
                    "status": "PASS",
                    "printer": "Bambu Lab P1S (0.4mm nozzle)",
                    "print_time_seconds": round(total_sec, 2),
                    "print_time_formatted": f"{mins}m {secs}s ({round(total_sec / 60.0, 1)} min)",
                    "filament_length_mm": gcode_metrics.get("filament_length_mm", 0.0),
                    "filament_volume_cm3": gcode_metrics.get("filament_volume_cm3", 0.0),
                    "filament_weight_g": gcode_metrics.get("filament_weight_g", round(gcode_metrics.get("filament_volume_cm3", 0.0) * 1.24, 2)),
                    "layer_count": gcode_metrics.get("layer_count", int(round(total_sec / 15.0))),
                    "layer_height_mm": slice_data.get("layer_height", 0.20),
                    "feature_type_times": feature_times,
                    "infill_time_seconds": round(feature_times.get("Sparse infill", 0.0), 2),
                    "wall_time_seconds": round(feature_times.get("Inner wall", 0.0) + feature_times.get("Outer wall", 0.0), 2),
                    "travel_time_seconds": round(feature_times.get("Travel", 0.0), 2),
                    "gcode_file": gcode_path,
                    "result_json_file": result_json_path,
                }
            else:
                gcode_metrics = _parse_gcode_header(gcode_path)
                total_sec = gcode_metrics.get("print_time_seconds", 0.0)
                if total_sec > 0:
                    mins = int(total_sec // 60)
                    secs = int(total_sec % 60)
                    return {
                        "status": "PASS",
                        "printer": "Bambu Lab P1S (0.4mm nozzle)",
                        "print_time_seconds": round(total_sec, 2),
                        "print_time_formatted": f"{mins}m {secs}s ({round(total_sec / 60.0, 1)} min)",
                        "filament_length_mm": gcode_metrics.get("filament_length_mm", 0.0),
                        "filament_volume_cm3": gcode_metrics.get("filament_volume_cm3", 0.0),
                        "filament_weight_g": gcode_metrics.get("filament_weight_g", round(gcode_metrics.get("filament_volume_cm3", 0.0) * 1.24, 2)),
                        "layer_count": gcode_metrics.get("layer_count", 0),
                        "layer_height_mm": slice_data.get("layer_height", 0.20),
                        "feature_type_times": {},
                        "infill_time_seconds": 0.0,
                        "wall_time_seconds": 0.0,
                        "travel_time_seconds": 0.0,
                        "gcode_file": gcode_path,
                        "result_json_file": result_json_path,
                    }
                error_str = slice_data.get("error_string", "Slicing produced empty plates")
                return {
                    "status": "FAIL",
                    "error": error_str,
                    "raw_json": slice_data
                }
        else:
            return {
                "status": "FAIL",
                "return_code": proc.returncode,
                "stderr": proc.stderr,
                "stdout": proc.stdout,
            }

    except subprocess.TimeoutExpired:
        return {"status": "FAIL", "error": f"Slicing timed out after {timeout_sec}s"}
    except Exception as e:
        return {"status": "FAIL", "error": str(e)}


def _parse_gcode_header(gcode_path: str) -> Dict[str, Any]:
    """Parses Bambu G-code header comments for filament statistics and layer count."""
    metrics = {
        "filament_length_mm": 0.0,
        "filament_volume_cm3": 0.0,
        "filament_weight_g": 0.0,
        "layer_count": 0,
    }
    if not os.path.exists(gcode_path):
        return metrics

    try:
        with open(gcode_path, "r", encoding="utf-8", errors="ignore") as f:
            for _ in range(70):
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if "total filament length [mm]" in line:
                    val = line.split(":")[-1].strip()
                    metrics["filament_length_mm"] = float(val)
                elif "total filament volume [cm^3]" in line:
                    val = line.split(":")[-1].strip()
                    metrics["filament_volume_cm3"] = float(val)
                elif "total filament weight [g]" in line:
                    val = line.split(":")[-1].strip()
                    metrics["filament_weight_g"] = float(val)
                elif "total layer number" in line:
                    val = line.split(":")[-1].strip()
                    metrics["layer_count"] = int(val)
                elif "model printing time:" in line or "total estimated time:" in line:
                    import re
                    time_part = line.split("model printing time:")[-1].split(";")[0].strip()
                    h = re.search(r'(\d+)\s*h', time_part)
                    m = re.search(r'(\d+)\s*m', time_part)
                    s = re.search(r'(\d+)\s*s', time_part)
                    sec = 0.0
                    if h:
                        sec += float(h.group(1)) * 3600.0
                    if m:
                        sec += float(m.group(1)) * 60.0
                    if s:
                        sec += float(s.group(1))
                    if sec > 0:
                        metrics["print_time_seconds"] = sec

        # If Bambu Studio reports 0g filament weight (due to template density 0), calculate from length
        if metrics.get("filament_weight_g", 0.0) <= 0.0 and metrics.get("filament_length_mm", 0.0) > 0.0:
            # Volume mm3 = length_mm * pi * (1.75 / 2)^2 = length_mm * 2.40528
            vol_mm3 = metrics["filament_length_mm"] * 2.4052818
            # Density PLA: 1.24 g / cm3 = 0.00124 g / mm3
            metrics["filament_weight_g"] = round(vol_mm3 * 0.00124, 2)

    except Exception:
        pass

    return metrics
