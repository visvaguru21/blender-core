"""
ParamaCraft Parametric Honeycomb Wall Storage Tile / Peg Grid
Engine: build123d
"""

import math
from build123d import *

# Injected parameters
hex_radius = float(params.get("hex_radius", 14.0))
wall_thickness = float(params.get("wall_thickness", 2.8))
grid_rows = int(params.get("grid_rows", 3))
grid_cols = int(params.get("grid_cols", 3))
tile_depth = float(params.get("tile_depth", 8.0))
has_mount_holes = bool(params.get("has_mount_holes", True))

# Hex geometry calculations
dx = math.sqrt(3) * hex_radius + wall_thickness
dy = 1.5 * hex_radius + (wall_thickness * math.sqrt(3) / 2.0)

total_w = grid_cols * dx + 2 * wall_thickness
total_h = grid_rows * dy + 2 * wall_thickness

with BuildPart() as panel:
    # Outer frame slab
    with BuildSketch(Plane.XY):
        RectangleRounded(total_w, total_h, radius=4.0)
    extrude(amount=tile_depth)
    
    # Hexagonal cells array
    start_x = -total_w / 2.0 + dx / 2.0 + wall_thickness
    start_y = -total_h / 2.0 + dy / 2.0 + wall_thickness
    
    for row in range(grid_rows):
        row_offset = (dx / 2.0) if (row % 2 == 1) else 0.0
        for col in range(grid_cols):
            cx = start_x + col * dx + row_offset
            cy = start_y + row * dy
            
            # Boundary check
            if abs(cx) < (total_w / 2.0 - hex_radius * 0.8) and abs(cy) < (total_h / 2.0 - hex_radius * 0.8):
                with BuildSketch(Plane.XY):
                    with Locations((cx, cy)):
                        RegularPolygon(radius=hex_radius, side_count=6)
                extrude(amount=tile_depth + 2.0, mode=Mode.SUBTRACT)
                
    # Corner screw mounting holes
    if has_mount_holes:
        corner_x = total_w / 2.0 - 8.0
        corner_y = total_h / 2.0 - 8.0
        with BuildSketch(Plane.XY):
            with Locations(
                (corner_x, corner_y),
                (-corner_x, corner_y),
                (corner_x, -corner_y),
                (-corner_x, -corner_y),
            ):
                Circle(2.2) # M4 screw
        extrude(amount=tile_depth + 2.0, mode=Mode.SUBTRACT)

part = panel.part
