#!/usr/bin/env python3
"""Quality-gated image-to-lithophane CLI for monochrome flat and arc panels."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

# Ensure repo root and src are on path
ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
for p in [str(ROOT_DIR), str(SRC_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from blender_core.lithophane import (
    AspectMode,
    ButtressSpec,
    ColorMode,
    FilamentProfile,
    LithophaneSpec,
    MountType,
    ShapeType,
    build_3mf_package,
    decompose_cmykw_layers,
    export_binary_stl,
    export_calibration_card_stl,
    generate_curved_arc_mesh,
    generate_cylinder_mesh,
    generate_flat_mesh,
    generate_globe_mesh,
    generate_lithophane_mesh,
    generate_step_wedge_card,
    get_filament_profile,
    list_filament_profiles,
    process_image_to_thickness,
    solve_extinction_coefficient,
)
from blender_core.runtime.web_api import generate_lithophane_job


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", "-i", type=str, help="Path to input image (PNG, JPEG, WEBP)")
    parser.add_argument("--shape", "-s", choices=[ShapeType.FLAT.value, ShapeType.CURVED_ARC.value], default="flat", help="Released geometry form")
    parser.add_argument("--width", "-w", type=float, default=100.0, help="Target physical width in mm")
    parser.add_argument("--height", "-H", type=float, default=100.0, help="Target physical height in mm")
    parser.add_argument("--radius", "-r", type=float, default=60.0, help="Legacy compatibility field; v2 arc radius is derived from width and angle")
    parser.add_argument("--arc-angle", type=float, default=120.0, help="Arc angle in degrees (for curved arc)")
    parser.add_argument("--min-thick", type=float, default=0.8, help="Minimum printable thickness in mm")
    parser.add_argument("--max-thick", type=float, default=3.0, help="Maximum shadow thickness in mm")
    parser.add_argument("--layer-height", type=float, default=0.08, help="Slicer layer height in mm (0.08, 0.12)")
    parser.add_argument("--pitch", type=float, default=0.25, help="Mesh sampling pitch in mm (use 0.15 or 0.10 for finer, slower output)")
    parser.add_argument("--filament", type=str, default="generic_lithophane_pla_white", help="Filament profile ID")
    parser.add_argument("--gamma", type=float, default=2.0, help="Optical gamma compensation power")
    parser.add_argument("--aspect-mode", choices=[AspectMode.PRESERVE.value, AspectMode.CROP.value], default="preserve", help="Preserve the full photo or center-crop it")
    parser.add_argument("--deconv", action="store_true", help="Enable experimental Richardson-Lucy deconvolution")
    parser.add_argument("--dither", action="store_true", help="Enable experimental thickness quantization")
    parser.add_argument("--color-cmyk", action="store_true", help="Unavailable: color geometry remains quality-gated")
    parser.add_argument("--mount", choices=[MountType.NONE.value, MountType.FRAME_BORDER.value], default="frame_border", help="Released perimeter option")
    parser.add_argument("--outdir", "-o", type=str, default="artifacts/lithophane_output", help="Output directory")
    parser.add_argument("--blender", action="store_true", help="Require Blender evaluated-mesh audit and save the checked .blend")
    parser.add_argument("--lamp-adapter", choices=["philips_joyvision_27_32_v1"],
                        help="Fuse the fitted JoyVision collar; requires the 90x120 mm, 120-degree, framed panel settings and --blender")
    parser.add_argument("--calibrate", action="store_true", help="Generate 8-step calibration wedge card STL")
    parser.add_argument("--solve-mu", type=str, help="Comma-separated 8 measured intensities to solve extinction mu")

    args = parser.parse_args()
    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    # 1. Optical Calibration Card Generation
    if args.calibrate:
        cal_path = outdir / "calibration_step_wedge.stl"
        export_calibration_card_stl(cal_path)
        print(f"Calibration step-wedge STL exported: {cal_path}")
        return

    # 2. Solver for Extinction Coefficient
    if args.solve_mu:
        intensities = [float(x.strip()) for x in args.solve_mu.split(",")]
        result = solve_extinction_coefficient(intensities)
        print("Optical Extinction Fit Results:")
        print(json.dumps(result, indent=2))
        return

    if not args.image:
        parser.error("--image is required unless --calibrate or --solve-mu is specified")

    img_path = Path(args.image).expanduser().resolve()
    if not img_path.is_file():
        raise FileNotFoundError(f"Image not found: {img_path}")

    if args.color_cmyk:
        parser.error("--color-cmyk is gated until multi-material geometry and slicer mapping pass QA")

    filament = get_filament_profile(args.filament, strict=True)

    spec = LithophaneSpec(
        shape=ShapeType(args.shape),
        lamp_adapter_id=args.lamp_adapter,
        width_mm=args.width,
        height_mm=args.height,
        radius_mm=args.radius,
        arc_angle_deg=args.arc_angle,
        min_thickness_mm=args.min_thick,
        max_thickness_mm=args.max_thick,
        layer_height_mm=args.layer_height,
        pitch_mm=args.pitch,
        filament_id=filament.filament_id,
        optical_gamma=args.gamma,
        aspect_mode=AspectMode(args.aspect_mode),
        enable_deconvolution=args.deconv,
        enable_dithering=args.dither,
        color_mode=ColorMode.MONOCHROME,
        mount_type=MountType(args.mount),
        border_width_mm=0.0 if args.mount == MountType.NONE.value else 3.0,
        buttress=ButtressSpec(enabled=False),
        add_mouse_ears=False,
    )
    spec.validate()
    result = generate_lithophane_job(
        img_path.read_bytes(),
        spec.to_dict(),
        ROOT_DIR,
        run_blender=args.blender,
    )

    copied = []
    for artifact in result["artifacts"]:
        source = ROOT_DIR / artifact["path"]
        destination = outdir / source.name
        shutil.copy2(source, destination)
        copied.append(str(destination))
    manifest_path = outdir / "state.json"
    manifest_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    copied.append(str(manifest_path))

    print(json.dumps({
        "task_id": result["task_id"],
        "status": result["status"],
        "gates": result["gates"],
        "copied_artifacts": copied,
        "limitations": result["limitations"],
    }, indent=2))


if __name__ == "__main__":
    main()
