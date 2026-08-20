"""
ParamaCraft Parametric Reinforced L-Bracket
Engine: build123d
"""

from build123d import *

# Injected parameters
arm_length_a = float(params.get("arm_length_a", 45.0))
arm_length_b = float(params.get("arm_length_b", 45.0))
bracket_width = float(params.get("bracket_width", 28.0))
thickness = float(params.get("thickness", 4.0))
hole_diameter = float(params.get("hole_diameter", 4.5))
has_gusset = bool(params.get("has_gusset", True))
gusset_thickness = float(params.get("gusset_thickness", 3.0))

with BuildPart() as bracket:
    # 2D L-Profile
    with BuildSketch(Plane.XZ):
        with BuildLine():
            l1 = Line((0, 0), (arm_length_a, 0))
            l2 = Line((arm_length_a, 0), (arm_length_a, thickness))
            l3 = Line((arm_length_a, thickness), (thickness, thickness))
            l4 = Line((thickness, thickness), (thickness, arm_length_b))
            l5 = Line((thickness, arm_length_b), (0, arm_length_b))
            l6 = Line((0, arm_length_b), (0, 0))
        make_face()
    extrude(amount=bracket_width)
    
    # Mounting holes on Arm A
    with BuildSketch(Plane.XY):
        with Locations((arm_length_a * 0.65, bracket_width / 2.0)):
            Circle(hole_diameter / 2.0)
    extrude(amount=-thickness - 2.0, mode=Mode.SUBTRACT)
    
    # Mounting holes on Arm B
    with BuildSketch(Plane.YZ):
        with Locations((bracket_width / 2.0, arm_length_b * 0.65)):
            Circle(hole_diameter / 2.0)
    extrude(amount=thickness + 2.0, mode=Mode.SUBTRACT)
    
    # Central reinforcing gusset
    if has_gusset:
        with BuildSketch(Plane.XZ):
            g_offset = max(2.0, thickness)
            g_len_a = arm_length_a * 0.8
            g_len_b = arm_length_b * 0.8
            with BuildLine():
                gl1 = Line((g_offset, g_offset), (g_len_a, g_offset))
                gl2 = Line((g_len_a, g_offset), (g_offset, g_len_b))
                gl3 = Line((g_offset, g_len_b), (g_offset, g_offset))
            make_face()
        extrude(
            amount=gusset_thickness,
            both=True
        )

part = bracket.part
