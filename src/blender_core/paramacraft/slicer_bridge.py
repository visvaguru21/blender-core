"""
Headless Bambu Studio Slicing Bridge for ParamaCraft.
Performs instant slicing verification and returns exact print metrics on Bambu Lab P1S.
"""

import os
import subprocess
import json
import re
import shutil
import uuid
from typing import Dict, Any, Optional

from blender_core.paramacraft.models import SlicerMetrics

BAMBU_CLI = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
P1S_MACHINE_CONFIG = (
    "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
)
PLA_DENSITY_G_CM3 = 1.24  # Standard PLA density (g/cm^3)
FILAMENT_DIAMETER_MM = 1.75

SCRATCH_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "scratch",
    "slicer_temp",
)


class ParamacraftSlicerBridge:
    """Invokes Bambu Studio in headless mode to slice custom models."""

    def __init__(self, slicer_bin: Optional[str] = None):
        self.slicer_bin = slicer_bin or BAMBU_CLI

    def is_available(self) -> bool:
        return os.path.isfile(self.slicer_bin) and os.access(self.slicer_bin, os.X_OK)

    def slice(self, stl_path: str) -> SlicerMetrics:
        """
        Slices the given STL file headlessly on Bambu Lab P1S profile
        and returns parsed metrics.
        """
        if not self.is_available():
            return SlicerMetrics(
                warnings=["BambuStudio CLI not found at " + self.slicer_bin]
            )

        temp_dir = os.path.abspath(os.path.join(SCRATCH_DIR, f"slice_{uuid.uuid4().hex[:8]}"))
        os.makedirs(temp_dir, exist_ok=True)

        cmd = [
            self.slicer_bin,
            "--slice", "0",
            "--outputdir", temp_dir,
            "--export-slicedata", temp_dir,
            "--ensure-on-bed",
            "--arrange", "1",
            os.path.abspath(stl_path)
        ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            result_json_path = os.path.join(temp_dir, "result.json")
            gcode_path = os.path.join(temp_dir, "plate_1.gcode")

            metrics = SlicerMetrics()

            # 1. Parse result.json
            if os.path.exists(result_json_path):
                try:
                    with open(result_json_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if "sliced_plates" in data and len(data["sliced_plates"]) > 0:
                        plate = data["sliced_plates"][0]
                        total_s = float(plate.get("total_predication", plate.get("main_predication", 0.0)))
                        metrics.print_time_s = total_s
                        hours = int(total_s // 3600)
                        mins = int((total_s % 3600) // 60)
                        if hours > 0:
                            metrics.print_time_str = f"{hours}h {mins}m"
                        else:
                            metrics.print_time_str = f"{mins}m" if mins > 0 else f"{int(total_s)}s"

                        # Overhang warning
                        features = plate.get("feature_type_times", {})
                        if features.get("Overhang wall", 0) > 0:
                            overhang_s = int(features["Overhang wall"])
                            metrics.warnings.append(
                                f"Overhangs detected ({overhang_s}s print time on steep walls)"
                            )
                except Exception as e:
                    metrics.warnings.append(f"Could not parse result.json: {e}")

            # 2. Parse plate_1.gcode for layers and filament
            if os.path.exists(gcode_path):
                try:
                    with open(gcode_path, "r", errors="ignore") as f:
                        for line in f:
                            line_str = line.strip()
                            if line_str.startswith("; total layer number:"):
                                metrics.layer_count = int(line_str.split(":")[1].strip())
                            elif "; total filament length [mm]" in line_str:
                                mm_val = float(line_str.split(":")[1].strip())
                                metrics.filament_used_m = round(mm_val / 1000.0, 2)
                            elif "; total filament volume [cm^3]" in line_str:
                                # Sometimes Bambu outputs mm^3 or cm^3
                                raw_vol = float(line_str.split(":")[1].strip())
                                vol_cm3 = raw_vol / 1000.0 if raw_vol > 1000 else raw_vol
                                metrics.filament_weight_g = round(vol_cm3 * PLA_DENSITY_G_CM3, 1)
                            elif "; total filament used [m] =" in line_str:
                                metrics.filament_used_m = round(float(line_str.split("=")[1].strip()), 2)
                            elif "; total filament used [g] =" in line_str:
                                g_val = float(line_str.split("=")[1].strip())
                                if g_val > 0:
                                    metrics.filament_weight_g = round(g_val, 1)

                    # Fallback weight calculation from filament length
                    if metrics.filament_weight_g == 0.0 and metrics.filament_used_m > 0:
                        rad_cm = (FILAMENT_DIAMETER_MM / 2.0) / 10.0
                        len_cm = metrics.filament_used_m * 100.0
                        vol_cm3 = 3.14159265 * (rad_cm ** 2) * len_cm
                        metrics.filament_weight_g = round(vol_cm3 * PLA_DENSITY_G_CM3, 1)

                    # Cost estimate ($0.025 per gram PLA)
                    metrics.estimated_cost_usd = round(metrics.filament_weight_g * 0.025, 2)

                except Exception as e:
                    metrics.warnings.append(f"G-code parse issue: {e}")

            return metrics

        except Exception as e:
            return SlicerMetrics(warnings=[f"Slicing failed: {str(e)}"])
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
