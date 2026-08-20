"""
ParamaCraft Parametric Precision Funnel with Air-Vent Ribs
Engine: build123d
"""

import math
from build123d import *

# Injected parameters
top_diameter = float(params.get("top_diameter", 75.0))
spout_diameter = float(params.get("spout_diameter", 12.0))
cone_height = float(params.get("cone_height", 50.0))
spout_length = float(params.get("spout_length", 30.0))
wall_thickness = float(params.get("wall_thickness", 2.0))
has_vent_ribs = bool(params.get("has_vent_ribs", True))
has_hang_loop = bool(params.get("has_hang_loop", True))

r_top_out = top_diameter / 2.0
r_spout_out = spout_diameter / 2.0
r_top_in = max(2.0, r_top_out - wall_thickness)
r_spout_in = max(1.5, r_spout_out - wall_thickness)

total_height = cone_height + spout_length

with BuildPart() as funnel:
    # Outer cone + spout
    with BuildSketch(Plane.XZ):
        with BuildLine():
            # 2D cross section of revolution
            p1 = (0, 0)
            p2 = (r_spout_out, 0)
            p3 = (r_spout_out, spout_length)
            p4 = (r_top_out, total_height)
            p5 = (r_top_in, total_height)
            p6 = (r_spout_in, spout_length)
            p7 = (r_spout_in, 0)
            
            l1 = Line(p2, p3)
            l2 = Line(p3, p4)
            l3 = Line(p4, p5)
            l4 = Line(p5, p6)
            l5 = Line(p6, p7)
            l6 = Line(p7, p2)
        make_face()
    revolve(axis=Axis.Z)
    
    # Exterior anti-glug air vent ribs on spout
    if has_vent_ribs:
        rib_count = 4
        for r_idx in range(rib_count):
            ang = 360.0 * r_idx / rib_count
            with BuildSketch(Plane.XY.rotated((0, 0, ang))):
                with Locations((r_spout_out, 0)):
                    Circle(1.0)
            extrude(amount=spout_length, mode=Mode.ADD)
            
    # Hanging loop on top rim
    if has_hang_loop:
        with BuildSketch(Plane.XY.offset(total_height - 3.0)):
            with Locations((r_top_out + 6.0, 0)):
                Circle(7.0)
                Circle(4.0, mode=Mode.SUBTRACT)
        extrude(amount=3.0, mode=Mode.ADD)

part = funnel.part
