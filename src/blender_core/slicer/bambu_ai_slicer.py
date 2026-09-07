import os
import subprocess
import json
import re
import sys
import shutil
from pathlib import Path

from blender_core.runtime.security import default_command_policy, CommandPolicyError

BAMBU_CLI = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
OUTPUT_DIR = "/tmp/bambu_ai_slicer"

def is_available() -> bool:
    return os.path.isfile(BAMBU_CLI) and os.access(BAMBU_CLI, os.X_OK)

def slice_model(stl_path, settings_path=None, output_dir=None):
    print(f"Slicing {stl_path}...")
    target_out = output_dir or OUTPUT_DIR
    
    if os.path.exists(target_out):
        shutil.rmtree(target_out)
    os.makedirs(target_out, exist_ok=True)

    if not is_available():
        print(f"[slicer] BambuStudio binary not found at {BAMBU_CLI}", file=sys.stderr)
        return False
    
    cmd = [
        BAMBU_CLI,
        "--slice", "0",
        "--outputdir", target_out,
        "--ensure-on-bed",
        "--arrange", "1",
        "--scale", "0.8"
    ]
    if settings_path:
        machine_config = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
        cmd.extend(["--load-settings", f"{machine_config};{settings_path}"])
    cmd.append(stl_path)
    
    policy = default_command_policy(extra_executables=[BAMBU_CLI], timeout_seconds=120)
    try:
        result = policy.run(cmd, capture_output=True)
        if result.returncode != 0:
            print(f"Error slicing (exit {result.returncode}): {result.stderr}")
            return False
    except (CommandPolicyError, subprocess.SubprocessError) as e:
        print(f"Error slicing: {e}")
        return False
        
    return True


def analyze_results():
    result_json_path = os.path.join(OUTPUT_DIR, "result.json")
    gcode_path = os.path.join(OUTPUT_DIR, "plate_1.gcode")
    
    if not os.path.exists(result_json_path) or not os.path.exists(gcode_path):
        print("Slicing completed but output files not found.")
        return None
        
    analysis = {
        "status": "success",
        "metrics": {},
        "diagnostics": {
            "max_speed_mm_s": 0,
            "layer_count": 0,
            "warnings": []
        }
    }
    
    # 1. Parse result.json
    try:
        with open(result_json_path, 'r') as f:
            data = json.load(f)
            if "sliced_plates" in data and len(data["sliced_plates"]) > 0:
                p = data["sliced_plates"][0]
                total_time = p.get("total_predication", 0)
                analysis["metrics"]["print_time_s"] = total_time
                hours = int(total_time // 3600)
                minutes = int((total_time % 3600) // 60)
                analysis["metrics"]["print_time_str"] = f"{hours}h {minutes}m"
                analysis["metrics"]["warning_message"] = p.get("warning_message", "")
                
                # Check feature times
                features = p.get("feature_type_times", {})
                if features.get("Overhang wall", 0) > 0:
                    analysis["diagnostics"]["warnings"].append(f"Overhangs detected (Print time: {int(features['Overhang wall'])}s)")
                    
    except Exception as e:
        analysis["diagnostics"]["warnings"].append(f"Failed to parse result.json: {e}")
        
    # 2. Parse G-code for deeper diagnostics
    try:
        with open(gcode_path, 'r') as f:
            max_feedrate = 0
            layer_count = 0
            total_filament_m = 0.0
            
            for line in f:
                if line.startswith("; total layer number:"):
                    try:
                        layer_count = int(line.split(":")[1].strip())
                    except: pass
                elif line.startswith("; total filament used [m] ="):
                    try:
                        total_filament_m = float(line.split("=")[1].strip())
                    except: pass
                elif line.startswith("G1") or line.startswith("G0"):
                    match = re.search(r'F(\d+\.?\d*)', line)
                    if match:
                        f_val = float(match.group(1))
                        if f_val > max_feedrate:
                            max_feedrate = f_val
                            
            analysis["diagnostics"]["max_speed_mm_s"] = round(max_feedrate / 60.0, 2)
            analysis["metrics"]["filament_used_m"] = total_filament_m
            
            if layer_count == 0:
                f.seek(0)
                layer_count = sum(1 for line in f if "; LAYER_CHANGE" in line)
                
            analysis["diagnostics"]["layer_count"] = layer_count
            
            if analysis["diagnostics"]["max_speed_mm_s"] > 500:
                analysis["diagnostics"]["warnings"].append(
                    f"Very high travel/print speed detected ({analysis['diagnostics']['max_speed_mm_s']} mm/s)."
                )
    except Exception as e:
        analysis["diagnostics"]["warnings"].append(f"Failed to parse gcode: {e}")
        
    return analysis

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python bambu_ai_slicer.py <path_to_stl> [settings_json_path]")
        sys.exit(1)
        
    stl = sys.argv[1]
    settings = sys.argv[2] if len(sys.argv) > 2 else None
    if slice_model(stl, settings):
        analysis = analyze_results()
        if analysis:
            # Output structured JSON
            print(json.dumps(analysis, indent=2))
