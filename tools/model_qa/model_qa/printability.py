import json
import os
import subprocess
import trimesh

P1S_ENVELOPE_DESIGN = [250.0, 250.0, 250.0]
P1S_ENVELOPE_HARD = [256.0, 256.0, 256.0]
MIN_FOOTPRINT_AREA = 100.0

BAMBU_STUDIO_BIN = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
DEFAULT_MACHINE_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
DEFAULT_PROCESS_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/process/0.20mm Standard @BBL X1C.json"
DEFAULT_FILAMENT_PROFILE = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/Bambu PLA Basic @BBL P1S 0.4 nozzle.json"


def check_p1s_printability(mesh_input):
    """Evaluates Bambu Lab P1S FDM printability constraints (envelope limit 250³ mm, first layer bed contact, steep overhangs).

    :param mesh_input: File path (str) or loaded trimesh.Trimesh object
    :return: dict of printability evaluation results
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    extents = [float(x) for x in mesh.extents]

    envelope_pass = all(extents[i] <= P1S_ENVELOPE_DESIGN[i] for i in range(3))
    hard_envelope_pass = all(extents[i] <= P1S_ENVELOPE_HARD[i] for i in range(3))

    face_normals = mesh.face_normals
    overhang_faces = int((face_normals[:, 2] < -0.7071).sum()) if len(face_normals) > 0 else 0

    z_min = mesh.bounds[0][2]
    bottom_faces = (abs(mesh.vertices[mesh.faces][:, :, 2].mean(axis=1) - z_min) < 0.1)
    footprint_area = float(mesh.area_faces[bottom_faces].sum()) if bottom_faces.any() else 0.0

    checks = [
        {
            "check": "Build Volume Envelope",
            "measured": f"{extents[0]:.1f} x {extents[1]:.1f} x {extents[2]:.1f} mm",
            "threshold": "≤ 250 x 250 x 250 mm (design envelope)",
            "status": "PASS" if envelope_pass else ("WARN" if hard_envelope_pass else "FAIL"),
            "remediation": "Propose splitting part with alignment joints if >250mm"
        },
        {
            "check": "First-Layer Bed Footprint Area",
            "measured": f"{footprint_area:.1f} mm²",
            "threshold": f"≥ {MIN_FOOTPRINT_AREA:.1f} mm²",
            "status": "PASS" if footprint_area >= MIN_FOOTPRINT_AREA else "WARN",
            "remediation": "Add brim/raft in slicer if bed contact area is small"
        },
        {
            "check": "Steep Overhangs (>45°)",
            "measured": f"{overhang_faces} steep overhang faces detected",
            "threshold": "0 un-supported steep overhangs",
            "status": "PASS" if overhang_faces == 0 else "INFO",
            "remediation": "Add 45° chamfers or configure support structures in slicer"
        }
    ]

    return {
        "gate": "G4",
        "overall": "PASS" if hard_envelope_pass else "FAIL",
        "extents": extents,
        "footprint_area": footprint_area,
        "overhang_faces": overhang_faces,
        "checks": checks
    }


def run_slicer_dry_run(mesh_path, outdir=None):
    """Executes headless BambuStudio G-code slicing dry-run."""
    if not os.path.exists(BAMBU_STUDIO_BIN):
        return {"status": "SKIP", "reason": f"BambuStudio binary not found at {BAMBU_STUDIO_BIN}"}

    if not os.path.exists(mesh_path):
        return {"status": "FAIL", "reason": f"Input mesh file not found at {mesh_path}"}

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

            if slice_data.get("error_string") == "Success." and slice_data.get("sliced_plates"):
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
        return {"status": "FAIL", "return_code": proc.returncode, "stdout": proc.stdout}
    except Exception as e:
        return {"status": "FAIL", "error": str(e)}
