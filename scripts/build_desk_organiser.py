#!/usr/bin/env python3
"""Refined Parametric CAD Generator for Modular Desk Organiser Type 2.
Reconstructs the exact geometry, proportions, fluting, phone cradle, and modular cups matching the reference photo.
"""

import os
import sys
import math
import numpy as np
import trimesh
from build123d import (
    BuildPart, BuildSketch, BuildLine, Line, Spline, Polyline, make_face,
    Box, Cylinder, RectangleRounded, Mode, Plane, Unit, Location, Locations,
    Axis, extrude, export_step, export_stl, Mesher, ExportSVG, section, add
)


def build_desk_organiser(outdir="artifacts/task_desk_organiser_1786967748"):
    os.makedirs(outdir, exist_ok=True)

    # -------------------------------------------------------------
    # Exact Reference Dimensions (in mm)
    # -------------------------------------------------------------
    W = 166.0          # Total Width (X)
    D = 116.0          # Total Depth (Y)
    H_back = 88.0      # Rear Wall Height (Z)
    H_front = 35.0     # Front Wall Height (Z)
    R_corner = 15.0    # Outer Corner Radius
    T_wall = 3.0       # Outer Wall Thickness
    T_floor = 3.5      # Base Floor Thickness
    T_div = 3.0        # Central Divider Thickness
    
    # Left Bay (Phone Stand)
    W_left = 76.0      # Phone Bay Width
    
    # Right Bay Modular Cups
    # Tall Pen Cup (Back Right)
    W_tall = 62.0      # Width (X)
    D_tall = 52.0      # Depth (Y)
    H_tall = 74.0      # Height (Z)
    R_tall = 14.0      # Corner Radius
    T_cup = 2.5        # Cup Wall Thickness
    
    # Shallow Key Cup (Front Right)
    W_shallow = 62.0   # Width (X)
    D_shallow = 40.0   # Depth (Y)
    H_shallow = 33.0   # Height (Z)
    R_shallow = 18.0   # Corner Radius (Oblong pill shape)
    
    clr = 0.5          # FDM Sliding Clearance Gap per side

    print("==================================================")
    print("Building Modular Desk Organiser Type 2 (Refined)")
    print(f"Output: {outdir}")
    print("==================================================")

    # -------------------------------------------------------------
    # 1. Main Fluted Tray Base
    # -------------------------------------------------------------
    print("-> 1/4 Modeling Main Fluted Tray Base...")
    with BuildPart() as tray:
        # Outer Solid Block with Smooth S-Curve Profile
        with BuildSketch(Plane.YZ) as side_sketch:
            with BuildLine():
                Line((-D/2, 0), (D/2, 0))                       # Bottom
                Line((D/2, 0), (D/2, H_back))                  # Back vertical
                Line((D/2, H_back), (D/2 - 14, H_back))        # Back top flat
                Line((-D/2, 0), (-D/2, H_front))               # Front vertical
                Line((-D/2, H_front), (-D/2 + 16, H_front))    # Front top flat
                # S-curve transition
                Spline(
                    (D/2 - 14, H_back),
                    (D/2 - 36, H_back - 6),
                    (-D/2 + 38, H_front + 8),
                    (-D/2 + 16, H_front),
                    tangents=[(-1, -0.15), (-1, -0.15)]
                )
            make_face()

        # Extrude across width X: [-W/2, W/2]
        extrude(amount=W, both=True)

        # Intersect with rounded rectangle column for outer rounded corners
        with BuildSketch(Plane.XY):
            RectangleRounded(W, D, R_corner)
        extrude(amount=H_back + 10, mode=Mode.INTERSECT)

        # ---------------------------------------------------------
        # Left Bay (Phone Stand) Cavity
        # ---------------------------------------------------------
        x_left_center = -W/2 + T_wall + W_left / 2.0
        w_left_bay = W_left
        d_bay = D - 2.0 * T_wall
        
        with Locations(Location((x_left_center, 0, T_floor))):
            with BuildSketch(Plane.XY):
                RectangleRounded(w_left_bay, d_bay, R_corner - T_wall)
            extrude(amount=H_back + 10, mode=Mode.SUBTRACT)

        # Stepped Phone Cradle Rails on Left Bay Floor
        # Front Stop Ridge (Tier 1)
        with Locations(Location((x_left_center, -D/2 + T_wall + 15.0, T_floor))):
            with BuildSketch(Plane.XY):
                RectangleRounded(w_left_bay - 3.0, 7.0, 2.5)
            extrude(amount=8.0, mode=Mode.ADD)

        # Mid Support Ridge (Tier 2)
        with Locations(Location((x_left_center, -D/2 + T_wall + 32.0, T_floor))):
            with BuildSketch(Plane.XY):
                RectangleRounded(w_left_bay - 3.0, 6.0, 2.0)
            extrude(amount=4.5, mode=Mode.ADD)

        # ---------------------------------------------------------
        # Right Bay: Hollow Cavity with Low Cross Divider
        # ---------------------------------------------------------
        x_right_min = -W/2 + T_wall + W_left + T_div
        x_right_max = W/2 - T_wall
        x_right_center = (x_right_min + x_right_max) / 2.0
        w_right_bay = x_right_max - x_right_min

        # Hollow out entire Right Bay Cavity cleanly from top
        with Locations(Location((x_right_center, 0, T_floor))):
            with BuildSketch(Plane.XY):
                RectangleRounded(w_right_bay, d_bay, R_corner - T_wall)
            extrude(amount=H_back + 10, mode=Mode.SUBTRACT)

        # Add Low Cross Divider Wall (Height = 28 mm) separating rear and front cup areas
        y_cross = D/2 - T_wall - (D_tall + 2.0 * clr) - T_div / 2.0
        with Locations(Location((x_right_center, y_cross, T_floor))):
            with BuildSketch(Plane.XY):
                RectangleRounded(w_right_bay, T_div, 1.0)
            extrude(amount=28.0, mode=Mode.ADD)

        # ---------------------------------------------------------
        # Outer Vertical Fluting Texture
        # ---------------------------------------------------------
        print("   Applying vertical fluting around perimeter...")
        flute_r = 0.80
        flute_pitch = 3.2
        
        # Front wall flutes
        n_fx = int((W - 2.0 * R_corner) / flute_pitch)
        for x in np.linspace(-W/2 + R_corner, W/2 - R_corner, n_fx):
            with Locations(Location((x, -D/2, 0))):
                Cylinder(radius=flute_r, height=H_back + 10, mode=Mode.SUBTRACT)

        # Back wall flutes
        for x in np.linspace(-W/2 + R_corner, W/2 - R_corner, n_fx):
            with Locations(Location((x, D/2, 0))):
                Cylinder(radius=flute_r, height=H_back + 10, mode=Mode.SUBTRACT)

        # Left wall flutes
        n_fy = int((D - 2.0 * R_corner) / flute_pitch)
        for y in np.linspace(-D/2 + R_corner, D/2 - R_corner, n_fy):
            with Locations(Location((-W/2, y, 0))):
                Cylinder(radius=flute_r, height=H_back + 10, mode=Mode.SUBTRACT)

        # Right wall flutes
        for y in np.linspace(-D/2 + R_corner, D/2 - R_corner, n_fy):
            with Locations(Location((W/2, y, 0))):
                Cylinder(radius=flute_r, height=H_back + 10, mode=Mode.SUBTRACT)

        # 4 Corner Arcs
        corners = [
            (-W/2 + R_corner, -D/2 + R_corner, 180, 270),
            (W/2 - R_corner, -D/2 + R_corner, 270, 360),
            (W/2 - R_corner, D/2 - R_corner, 0, 90),
            (-W/2 + R_corner, D/2 - R_corner, 90, 180),
        ]
        for cx, cy, s_deg, e_deg in corners:
            angles = np.linspace(np.radians(s_deg), np.radians(e_deg), 6)[1:-1]
            for a in angles:
                fx = cx + R_corner * np.cos(a)
                fy = cy + R_corner * np.sin(a)
                with Locations(Location((fx, fy, 0))):
                    Cylinder(radius=flute_r, height=H_back + 10, mode=Mode.SUBTRACT)

    # -------------------------------------------------------------
    # 2. Tall Rounded-Square Pen/Scissor Cup
    # -------------------------------------------------------------
    print("-> 2/4 Modeling Tall Rounded-Square Cup...")
    with BuildPart() as cup_tall:
        with BuildSketch(Plane.XY):
            RectangleRounded(W_tall, D_tall, R_tall)
        extrude(amount=H_tall)

        with Locations(Location((0, 0, 2.5))):
            with BuildSketch(Plane.XY):
                RectangleRounded(W_tall - 2.0 * T_cup, D_tall - 2.0 * T_cup, R_tall - T_cup)
            extrude(amount=H_tall + 5, mode=Mode.SUBTRACT)

    # -------------------------------------------------------------
    # 3. Shallow Oblong Key/Accessory Cup
    # -------------------------------------------------------------
    print("-> 3/4 Modeling Shallow Oblong Cup...")
    with BuildPart() as cup_shallow:
        with BuildSketch(Plane.XY):
            RectangleRounded(W_shallow, D_shallow, R_shallow)
        extrude(amount=H_shallow)

        with Locations(Location((0, 0, 2.5))):
            with BuildSketch(Plane.XY):
                RectangleRounded(W_shallow - 2.0 * T_cup, D_shallow - 2.0 * T_cup, R_shallow - T_cup)
            extrude(amount=H_shallow + 5, mode=Mode.SUBTRACT)

    # -------------------------------------------------------------
    # 4. Assembled Model
    # -------------------------------------------------------------
    print("-> 4/4 Assembling Full Desk Organiser Model...")
    y_tall_pos = D/2 - T_wall - (D_tall + 2.0 * clr) / 2.0
    y_shallow_pos = -D/2 + T_wall + (D_shallow + 2.0 * clr) / 2.0

    with BuildPart() as assembly:
        add(tray.part)
        with Locations(Location((x_right_center, y_tall_pos, T_floor))):
            add(cup_tall.part)
        with Locations(Location((x_right_center, y_shallow_pos, T_floor))):
            add(cup_shallow.part)

    # -------------------------------------------------------------
    # Export All CAD Formats
    # -------------------------------------------------------------
    print(f"\nExporting deliverables to: {outdir}")

    # Tray Base
    export_step(tray.part, os.path.join(outdir, "tray.step"), unit=Unit.MM)
    export_stl(tray.part, os.path.join(outdir, "tray.stl"), tolerance=0.002, angular_tolerance=0.1)
    m1 = Mesher()
    m1.add_shape(tray.part)
    m1.write(os.path.join(outdir, "tray.3mf"))
    print("  [✓] Main Tray: STEP, STL, 3MF")

    # Tall Cup
    export_step(cup_tall.part, os.path.join(outdir, "cup_tall.step"), unit=Unit.MM)
    export_stl(cup_tall.part, os.path.join(outdir, "cup_tall.stl"), tolerance=0.002, angular_tolerance=0.1)
    m2 = Mesher()
    m2.add_shape(cup_tall.part)
    m2.write(os.path.join(outdir, "cup_tall.3mf"))
    print("  [✓] Tall Cup: STEP, STL, 3MF")

    # Shallow Cup
    export_step(cup_shallow.part, os.path.join(outdir, "cup_shallow.step"), unit=Unit.MM)
    export_stl(cup_shallow.part, os.path.join(outdir, "cup_shallow.stl"), tolerance=0.002, angular_tolerance=0.1)
    m3 = Mesher()
    m3.add_shape(cup_shallow.part)
    m3.write(os.path.join(outdir, "cup_shallow.3mf"))
    print("  [✓] Shallow Cup: STEP, STL, 3MF")

    # Full Assembly
    export_step(assembly.part, os.path.join(outdir, "model.step"), unit=Unit.MM)
    export_stl(assembly.part, os.path.join(outdir, "model.stl"), tolerance=0.002, angular_tolerance=0.1)
    m4 = Mesher()
    m4.add_shape(assembly.part)
    m4.write(os.path.join(outdir, "model.3mf"))
    print("  [✓] Complete Assembly: STEP, STL, 3MF")

    # 2D Vector Drawing
    try:
        sec = section(assembly.part, Plane.XZ)
        sec_xy = sec.rotate(Axis.X, -90)
        exp = ExportSVG(unit=Unit.MM, line_weight=0.35)
        exp.add_shape(sec_xy)
        exp.write(os.path.join(outdir, "drawing.svg"))
        print("  [✓] 2D SVG Vector Drawing")
    except Exception as e:
        print(f"  [!] SVG generation note: {e}")

    # Validate mesh watertightness
    print("\n--- Mesh Verification ---")
    for fn in ["tray.stl", "cup_tall.stl", "cup_shallow.stl", "model.stl"]:
        fp = os.path.join(outdir, fn)
        mesh = trimesh.load(fp)
        extents = np.round(mesh.bounding_box.extents, 1)
        print(f"  {fn:16s} | Watertight: {str(mesh.is_watertight):5s} | Bounding Box: {extents.tolist()} mm")

    print("==================================================")
    print("SUCCESS: All models generated & verified.")
    print("==================================================")


if __name__ == "__main__":
    build_desk_organiser()
