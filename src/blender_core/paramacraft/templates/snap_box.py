"""
ParamaCraft Parametric Precision Snap-Fit Box & Container
Engine: build123d
"""

from build123d import *

# Injected parameters
inner_length = float(params.get("inner_length", 60.0))
inner_width = float(params.get("inner_width", 40.0))
inner_height = float(params.get("inner_height", 25.0))
wall_thickness = float(params.get("wall_thickness", 2.0))
corner_radius = float(params.get("corner_radius", 3.0))
floor_thickness = float(params.get("floor_thickness", 2.0))
lip_height = float(params.get("lip_height", 3.0))

outer_length = inner_length + 2 * wall_thickness
outer_width = inner_width + 2 * wall_thickness
total_height = inner_height + floor_thickness

with BuildPart() as box_builder:
    # Outer box
    with BuildSketch(Plane.XY):
        RectangleRounded(outer_length, outer_width, radius=corner_radius)
    extrude(amount=total_height)
    
    # Internal hollow cavity
    with BuildSketch(Plane.XY.offset(floor_thickness)):
        inner_r = max(0.5, corner_radius - wall_thickness)
        RectangleRounded(inner_length, inner_width, radius=inner_r)
    extrude(amount=inner_height + 5.0, mode=Mode.SUBTRACT)
    
    # Precision inner rim / lip for snap lid nesting
    with BuildSketch(Plane.XY.offset(total_height)):
        lip_r = max(0.5, corner_radius - wall_thickness / 2.0)
        RectangleRounded(
            inner_length + wall_thickness,
            inner_width + wall_thickness,
            radius=lip_r
        )
    extrude(amount=lip_height)
    
    # Hollow out the lip center
    with BuildSketch(Plane.XY.offset(total_height - 1.0)):
        RectangleRounded(inner_length, inner_width, radius=inner_r)
    extrude(amount=lip_height + 3.0, mode=Mode.SUBTRACT)

part = box_builder.part
