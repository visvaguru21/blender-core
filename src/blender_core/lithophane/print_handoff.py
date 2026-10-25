"""Truthful printer-envelope and slicer handoff data for lithophane panels."""

from __future__ import annotations

import math
from pathlib import Path
import subprocess
import sys
from typing import Any


def validate_print_settings(volume: dict | None, brim_width_mm: float) -> None:
    if not isinstance(brim_width_mm, (int, float)) or isinstance(brim_width_mm, bool) or not math.isfinite(brim_width_mm) or not 0 <= brim_width_mm <= 30:
        raise ValueError("brim_width_mm must be between 0 and 30 mm")
    if volume is None:
        return
    if not isinstance(volume, dict) or set(volume) != {"x", "y", "z"}:
        raise ValueError("printer_volume_mm must contain x, y, z in millimeters")
    for axis, value in volume.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"printer_volume_mm.{axis} must be positive and finite")


def evaluate_print_fit(mesh_qa: dict[str, Any], volume: dict | None, brim_width_mm: float) -> dict[str, Any]:
    validate_print_settings(volume, brim_width_mm)
    extents = mesh_qa.get("extents_mm")
    if not extents:
        return {"status": "BLOCKED", "reason": "Validated mesh extents are unavailable"}
    footprint = [extents[0] + 2 * brim_width_mm, extents[1] + 2 * brim_width_mm, extents[2]]
    if volume is None:
        return {"status": "BLOCKED", "reason": "Printer build volume is unknown",
                "required_envelope_mm": footprint, "includes_brim": brim_width_mm > 0}
    available = [volume["x"], volume["y"], volume["z"]]
    fits = all(required <= allowed for required, allowed in zip(footprint, available))
    return {
        "status": "PASS" if fits else "FAIL",
        "required_envelope_mm": footprint,
        "available_envelope_mm": available,
        "includes_brim": brim_width_mm > 0,
        "note": "Rectangular envelope only; bed exclusions, supports, purge structures and placement still need slicer inspection",
    }


def slicing_guidance(layer_height_mm: float, nozzle_mm: float) -> dict[str, Any]:
    return {
        "orientation": "upright with the photographed aperture vertical, unless a verified profile says otherwise",
        "cross_section": "inspect every image-bearing layer for a solid optical path; sparse infill can show through",
        "nozzle_mm": nozzle_mm,
        "layer_height_mm": layer_height_mm,
        "status": "generic_unverified_recipe",
        "checks": [
            "Confirm millimeter scale and front/back orientation after import",
            "Inspect thin regions, frame, seams, brim and full toolpath layer by layer",
            "Keep the selected material, nozzle, line width, flow and light setup with the calibration record",
            "Measure a coupon and view it under a diffuse backlight before the full print",
        ],
    }


MACOS_SLICER_APPS = {
    "bambu_studio": Path("/Applications/BambuStudio.app"),
    "prusa_slicer": Path("/Applications/PrusaSlicer.app"),
    "orca_slicer": Path("/Applications/OrcaSlicer.app"),
}


def available_local_slicers() -> list[dict[str, Any]]:
    """Report only explicitly supported local app bundles; no shell discovery."""
    if sys.platform != "darwin":
        return []
    return [
        {"id": app_id, "name": app_id.replace("_", " ").title(), "available": path.is_dir()}
        for app_id, path in MACOS_SLICER_APPS.items()
    ]


def open_model_in_slicer(stl_path: Path, slicer_id: str) -> dict[str, Any]:
    """User-initiated macOS handoff; no G-code export or printer connection."""
    if sys.platform != "darwin" or slicer_id not in MACOS_SLICER_APPS:
        raise ValueError("Choose an installed supported macOS slicer")
    app = MACOS_SLICER_APPS[slicer_id]
    if not app.is_dir():
        raise ValueError("The selected slicer is not installed")
    stl_path = Path(stl_path).resolve()
    if not stl_path.is_file() or stl_path.suffix.lower() != ".stl":
        raise ValueError("Checked STL is unavailable")
    result = subprocess.run(
        ["/usr/bin/open", "-a", str(app), str(stl_path)],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or "The slicer could not open the model")[:500])
    return {"status": "OPENED", "slicer": slicer_id, "stl_path": str(stl_path),
            "slicer_import_gate": "BLOCKED", "note": "Inspect the model and every image-bearing layer in the slicer"}
