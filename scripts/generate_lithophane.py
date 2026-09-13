#!/usr/bin/env python3
"""
Production-Grade Image-to-Lithophane CLI.

Transforms images into verified 2-manifold solid lithophanes:
- Turbid scatter deconvolution (Richardson-Lucy)
- Beer-Lambert optical transmittance mapping
- Floyd-Steinberg discrete layer height error diffusion
- Flat, Curved Arc, 360 Cylinder, and Globe geometries
- Anti-wobble buttress fins and mouse-ear anchor brims
- Subtractive CMYKW multi-volume Bambu AMS 3MF packaging
- Headless Blender integration with Random Walk SSS and triple evidence views
"""

import argparse
import json
import os
from pathlib import Path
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", "-i", type=str, help="Path to input image (PNG, JPEG, WEBP)")
    parser.add_argument("--shape", "-s", choices=[s.value for s in ShapeType], default="flat", help="Geometry form factor")
    parser.add_argument("--width", "-w", type=float, default=100.0, help="Target physical width in mm")
    parser.add_argument("--height", "-H", type=float, default=100.0, help="Target physical height in mm")
    parser.add_argument("--radius", "-r", type=float, default=60.0, help="Radius in mm (for curved arc, cylinder, globe)")
    parser.add_argument("--arc-angle", type=float, default=120.0, help="Arc angle in degrees (for curved arc)")
    parser.add_argument("--min-thick", type=float, default=0.8, help="Minimum printable thickness in mm")
    parser.add_argument("--max-thick", type=float, default=3.0, help="Maximum shadow thickness in mm")
    parser.add_argument("--layer-height", type=float, default=0.08, help="Slicer layer height in mm (0.08, 0.12)")
    parser.add_argument("--pitch", type=float, default=0.15, help="Mesh sampling pitch in mm")
    parser.add_argument("--filament", type=str, default="bambu_pla_basic_white", help="Filament profile ID")
    parser.add_argument("--gamma", type=float, default=2.0, help="Optical gamma compensation power")
    parser.add_argument("--no-deconv", action="store_true", help="Disable Richardson-Lucy PSF deconvolution")
    parser.add_argument("--no-dither", action="store_true", help="Disable layer error diffusion dithering")
    parser.add_argument("--color-cmyk", action="store_true", help="Enable 4-color subtractive CMYKW multi-volume generation")
    parser.add_argument("--mount", choices=[m.value for m in MountType], default="frame_border", help="Perimeter mounting style")
    parser.add_argument("--no-buttress", action="store_true", help="Disable anti-wobble rear buttress fins")
    parser.add_argument("--no-mouse-ears", action="store_true", help="Disable corner mouse-ear anchor brims")
    parser.add_argument("--outdir", "-o", type=str, default="artifacts/lithophane_output", help="Output directory")
    parser.add_argument("--blender", action="store_true", help="Run in Blender to create scene, SSS materials, and evidence renders")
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

    filament = get_filament_profile(args.filament)

    spec = LithophaneSpec(
        shape=ShapeType(args.shape),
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
        enable_deconvolution=not args.no_deconv,
        enable_dithering=not args.no_dither,
        color_mode=ColorMode.CMYKW_SUBTRACTIVE if args.color_cmyk else ColorMode.MONOCHROME,
        mount_type=MountType(args.mount),
        buttress=ButtressSpec(enabled=not args.no_buttress),
        add_mouse_ears=not args.no_mouse_ears,
    )

    print(f"[*] Processing image: {img_path}")
    print(f"[*] Shape: {spec.shape.value}, Dimensions: {spec.width_mm}x{spec.height_mm}mm, Pitch: {spec.pitch_mm}mm")
    print(f"[*] Optical Profile: {filament.name} (mu={filament.extinction_coeff_mu}, gamma={spec.optical_gamma})")

    t0 = time.time()
    thickness_grid, rgb_grid = process_image_to_thickness(img_path, spec, filament)
    print(f"[+] Optical DSP complete in {time.time() - t0:.2f}s. Grid shape: {thickness_grid.shape}")

    # Color Mode vs Monochrome Mode
    if spec.color_mode == ColorMode.CMYKW_SUBTRACTIVE:
        print("[*] Synthesizing subtractive CMYKW multi-volume shells...")
        layers = decompose_cmykw_layers(rgb_grid, spec)
        mesh_volumes = {}
        for layer_name, layer_thick in layers.items():
            sub_spec = LithophaneSpec.from_dict(spec.to_dict())
            sub_spec.add_mouse_ears = (layer_name == "white")  # Mouse ears on base layer only
            v, f = generate_lithophane_mesh(layer_thick, sub_spec)
            mesh_volumes[layer_name] = (v, f)
            print(f"    - Layer '{layer_name}': {len(v)} vertices, {len(f)} triangles")

        # Export multi-volume 3MF
        p_3mf = outdir / "lithophane_cmykw_ams.3mf"
        filament_mapping = {"white": 1, "cyan": 2, "magenta": 3, "yellow": 4}
        build_3mf_package(mesh_volumes, p_3mf, filament_mapping=filament_mapping, layer_height=spec.layer_height_mm)
        print(f"[+] Multi-body Bambu AMS 3MF exported: {p_3mf}")

        # Also export primary white substrate STL
        p_stl = outdir / "lithophane_white_substrate.stl"
        export_binary_stl(mesh_volumes["white"][0], mesh_volumes["white"][1], p_stl)
        print(f"[+] White substrate STL exported: {p_stl}")

        primary_verts, primary_faces = mesh_volumes["white"]
    else:
        print("[*] Generating single-material 2-manifold solid mesh...")
        t1 = time.time()
        primary_verts, primary_faces = generate_lithophane_mesh(thickness_grid, spec)
        print(f"[+] Mesh generated in {time.time() - t1:.2f}s: {len(primary_verts)} vertices, {len(primary_faces)} triangles")

        p_stl = outdir / "lithophane_model.stl"
        export_binary_stl(primary_verts, primary_faces, p_stl)
        print(f"[+] Watertight binary STL exported: {p_stl}")

        p_3mf = outdir / "lithophane_bambu.3mf"
        build_3mf_package({"lithophane": (primary_verts, primary_faces)}, p_3mf, layer_height=spec.layer_height_mm)
        print(f"[+] Bambu Studio 3MF packaged: {p_3mf}")

    # Headless Blender Evidence Rendering & Evaluated QA
    if args.blender:
        blender_bin = os.environ.get("BLENDER_BIN", "/opt/homebrew/bin/blender")
        print(f"[*] Launching Blender headless evidence audit via: {blender_bin}")

        runner_script = outdir / "run_blender_litho.py"
        spec_file = outdir / "spec.json"
        with open(spec_file, "w") as sf:
            json.dump(spec.to_dict(), sf, indent=2)

        npz_file = outdir / "mesh_data.npz"
        np.savez_compressed(npz_file, verts=primary_verts, faces=primary_faces)

        script_code = f"""
import sys
import json
from pathlib import Path
import numpy as np

# Ensure root paths
sys.path.insert(0, {repr(str(ROOT_DIR))})
sys.path.insert(0, {repr(str(SRC_DIR))})

from blender_core.lithophane import (
    LithophaneSpec,
    build_lithophane_in_blender,
    setup_dual_lighting_and_render_evidence,
    audit_lithophane_evaluated_geometry,
)

spec_data = json.loads(Path({repr(str(spec_file))}).read_text())
spec = LithophaneSpec.from_dict(spec_data)

mesh_data = np.load({repr(str(npz_file))})
verts = mesh_data["verts"]
faces = mesh_data["faces"]

obj = build_lithophane_in_blender(verts, faces, spec)
evidence = setup_dual_lighting_and_render_evidence(obj, spec, Path({repr(str(outdir))}))
report = audit_lithophane_evaluated_geometry(obj)

report_file = Path({repr(str(outdir))}) / "geometry_audit.json"
report_file.write_text(json.dumps(report, indent=2))
print("AUDIT_RESULT:" + json.dumps(report))
"""
        runner_script.write_text(script_code)

        cmd = [blender_bin, "--background", "--python-exit-code", "1", "--python", str(runner_script)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[!] Blender error:\n{res.stderr}\n{res.stdout}")
            sys.exit(res.returncode)
        else:
            print("[+] Headless Blender evidence rendering & evaluated audit complete:")
            for line in res.stdout.splitlines():
                if line.startswith("AUDIT_RESULT:"):
                    print("    " + line)

    print(f"\n[✓] All artifacts generated in: {outdir}")


if __name__ == "__main__":
    main()
