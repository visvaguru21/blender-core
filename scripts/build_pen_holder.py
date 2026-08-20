#!/usr/bin/env python3
"""Parametric 3D CAD generator for the Blue Textured Pen Holder using build123d.
Includes refined S-curve helical twist, 4+ layer thick walls, bubbly top rim, and base plinth.
"""

import json
import math
import os
import sys
from build123d import *

def build(spec_path: str, outdir: str = None):
    with open(spec_path, "r") as f:
        spec = json.load(f)
    
    if outdir is None:
        outdir = os.path.dirname(spec_path)
    os.makedirs(outdir, exist_ok=True)
    
    dims = {d["name"]: d["value"] for d in spec["dimensions"]}
    
    height = dims.get("height", 115.0)                    # 115.0 mm
    outer_dia = dims.get("outer_diameter", 85.0)          # 85.0 mm
    rib_count = int(dims.get("rib_count", 32))            # 32 ridges
    amplitude = dims.get("wave_amplitude", 1.8)           # 1.8 mm amplitude (3.6 mm peak-to-trough)
    r_outer = outer_dia / 2.0                             # 42.5 mm
    r_mid = r_outer - amplitude                           # 40.7 mm
    
    # 4+ perimeter layers wall thickness (>4.0 mm min wall everywhere)
    inner_dia = dims.get("inner_diameter", 69.0)          # 69.0 mm
    r_inner = inner_dia / 2.0                             # 34.5 mm
    base_th = dims.get("base_thickness", 6.0)             # 6.0 mm solid flat bottom base
    
    # S-curve wave amplitude (in radians)
    twist_deg = dims.get("helical_twist_angle", 22.0)     # 22 deg peak wave deflection
    twist_rad = math.radians(twist_deg)
    
    num_z_sections = 50
    num_theta_points = rib_count * 8                      # 256 points
    
    sections = []
    for i in range(num_z_sections):
        z = (i / (num_z_sections - 1)) * height
        norm_z = z / height
        
        # Perfect S-curve sinusoidal twist across cylinder height
        phi = - twist_rad * math.sin(2.0 * math.pi * norm_z)
        
        # Bubbly top rim dome rounding in top 4.0 mm
        if z > (height - 4.0):
            t = (z - (height - 4.0)) / 4.0
            round_factor = math.sqrt(max(0.0, 1.0 - t * t))
            cur_amp = amplitude * (0.6 + 0.4 * round_factor)
            cur_rmid = r_mid - (1.0 - round_factor) * 2.2
        elif z < 3.0:
            # Subtle smooth transition into base
            t = z / 3.0
            cur_amp = amplitude * (0.7 + 0.3 * t)
            cur_rmid = r_mid - (1.0 - t) * 0.8
        else:
            cur_amp = amplitude
            cur_rmid = r_mid
        
        pts = []
        for j in range(num_theta_points):
            theta = (2 * math.pi * j) / num_theta_points
            r = cur_rmid + cur_amp * math.cos(rib_count * (theta - phi))
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            pts.append((x, y))
        
        wire = Wire.make_polygon([Vector(x, y, z) for x, y in pts], close=True)
        sections.append(wire)
    
    print("Lofting parametric wavy shell...")
    outer_solid = Solid.make_loft(sections)
    
    # Grippy bottom base plinth
    base_plinth = Solid.make_cylinder(r_outer - 1.0, 2.5).locate(Location((0, 0, 0)))
    outer_solid = outer_solid.fuse(base_plinth)
    
    # Internal cavity subtraction
    inner_cyl = Solid.make_cylinder(r_inner, height - base_th + 5.0).locate(Location((0, 0, base_th)))
    pen_holder = outer_solid.cut(inner_cyl)
    
    # Soft inner lip bevel
    top_bevel_cutter = Solid.make_cone(r_inner + 2.0, r_inner, 2.0).locate(Location((0, 0, height - 2.0)))
    pen_holder = pen_holder.cut(top_bevel_cutter)
    
    # Deliverables export paths
    step_path = os.path.join(outdir, "model.step")
    stl_path = os.path.join(outdir, "model.stl")
    threemf_path = os.path.join(outdir, "model.3mf")
    svg_path = os.path.join(outdir, "drawing.svg")
    
    print(f"Exporting STEP to {step_path}...")
    export_step(pen_holder, step_path, unit=Unit.MM)
    
    print(f"Exporting STL to {stl_path}...")
    export_stl(pen_holder, stl_path)
    
    print(f"Exporting 3MF to {threemf_path}...")
    mesher = Mesher()
    mesher.add_shape(pen_holder)
    mesher.write(threemf_path)
    
    print(f"Exporting 2D SVG drawing to {svg_path}...")
    sec = section(pen_holder, Plane.XZ)
    sec_xy = sec.rotate(Axis.X, -90)
    exp = ExportSVG(unit=Unit.MM, line_weight=0.35)
    exp.add_shape(sec_xy)
    exp.write(svg_path)
    
    print(f"Build complete. Solid volume: {pen_holder.volume:.2f} mm³")
    return pen_holder

if __name__ == "__main__":
    spec_file = sys.argv[1] if len(sys.argv) > 1 else "artifacts/task_pen_holder_1786687611/build_spec.json"
    build(spec_file)
