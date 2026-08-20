"""
ParamaCraft Parametric Involute Spur Gear & Pinion
Engine: build123d
"""

import math
from build123d import *

# Injected parameters
teeth_count = int(params.get("teeth_count", 24))
module_pitch = float(params.get("module_pitch", 2.0))
gear_thickness = float(params.get("gear_thickness", 8.0))
bore_diameter = float(params.get("bore_diameter", 8.0))
has_keyway = bool(params.get("has_keyway", True))
has_spokes = bool(params.get("has_spokes", True))

# Gear calculations
pitch_radius = (teeth_count * module_pitch) / 2.0
addendum = 1.0 * module_pitch
dedendum = 1.25 * module_pitch
outer_radius = pitch_radius + addendum
root_radius = max(bore_diameter / 2.0 + 3.0, pitch_radius - dedendum)

# Construct 2D gear profile with teeth
tooth_angle = 2.0 * math.pi / teeth_count
half_tooth = tooth_angle / 2.0
quarter_tooth = tooth_angle / 4.0

profile_pts = []
for i in range(teeth_count):
    ang = i * tooth_angle
    
    # Root point 1
    a0 = ang - quarter_tooth * 0.9
    profile_pts.append((root_radius * math.cos(a0), root_radius * math.sin(a0)))
    
    # Flank up
    a1 = ang - quarter_tooth * 0.4
    profile_pts.append((pitch_radius * math.cos(a1), pitch_radius * math.sin(a1)))
    
    # Tip point 1
    a2 = ang - quarter_tooth * 0.2
    profile_pts.append((outer_radius * math.cos(a2), outer_radius * math.sin(a2)))
    
    # Tip point 2
    a3 = ang + quarter_tooth * 0.2
    profile_pts.append((outer_radius * math.cos(a3), outer_radius * math.sin(a3)))
    
    # Flank down
    a4 = ang + quarter_tooth * 0.4
    profile_pts.append((pitch_radius * math.cos(a4), pitch_radius * math.sin(a4)))
    
    # Root point 2
    a5 = ang + quarter_tooth * 0.9
    profile_pts.append((root_radius * math.cos(a5), root_radius * math.sin(a5)))

gear_wire = Wire.make_polygon([Vector(x, y, 0) for x, y in profile_pts], close=True)
gear_face = Face(gear_wire)
gear_solid = extrude(gear_face, amount=gear_thickness)

with BuildPart() as gear_builder:
    add(gear_solid)
    
    # Center shaft bore
    with BuildSketch(Plane.XY):
        Circle(bore_diameter / 2.0)
        # Keyway slot
        if has_keyway:
            with Locations((0, bore_diameter / 2.0 + 0.6)):
                Rectangle(2.5, 1.8)
    extrude(amount=gear_thickness + 2.0, mode=Mode.SUBTRACT)
    
    # Lightening spoke cutouts for larger gears
    if has_spokes and teeth_count >= 18:
        spoke_r = (pitch_radius + bore_diameter / 2.0) / 2.0
        cutout_radius = (pitch_radius - bore_diameter / 2.0) * 0.22
        num_spokes = 5 if teeth_count > 20 else 4
        
        for s in range(num_spokes):
            s_ang = 360.0 * s / num_spokes
            with BuildSketch(Plane.XY.rotated((0, 0, s_ang))):
                with Locations((spoke_r, 0)):
                    Circle(cutout_radius)
            extrude(amount=gear_thickness + 2.0, mode=Mode.SUBTRACT)

part = gear_builder.part
