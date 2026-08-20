"""
ParamaCraft Parametric Filament Spool Adapter / Hub Reducer
Engine: build123d
"""

import math
from build123d import *

# Injected parameters
spool_inner_dia = float(params.get("spool_inner_dia", 54.0))
holder_outer_dia = float(params.get("holder_outer_dia", 32.0))
adapter_width = float(params.get("adapter_width", 25.0))
flange_dia = float(params.get("flange_dia", 68.0))
flange_thickness = float(params.get("flange_thickness", 3.0))
rib_count = int(params.get("rib_count", 6))

r_spool = spool_inner_dia / 2.0
r_holder = holder_outer_dia / 2.0
r_flange = flange_dia / 2.0

with BuildPart() as adapter:
    # Outer core cylinder that inserts into spool
    with BuildSketch(Plane.XY):
        Circle(r_spool)
    extrude(amount=adapter_width)
    
    # Outer retaining flange lip
    with BuildSketch(Plane.XY):
        Circle(r_flange)
    extrude(amount=flange_thickness)
    
    # Central bore for spool holder spindle
    with BuildSketch(Plane.XY):
        Circle(r_holder)
    extrude(amount=adapter_width + 10.0, mode=Mode.SUBTRACT)
    
    # Material-saving pocket cutouts between ribs
    if rib_count >= 3 and (r_spool - r_holder) > 6.0:
        mid_r = (r_spool + r_holder) / 2.0
        pocket_thickness = (r_spool - r_holder) * 0.55
        pocket_w = (2.0 * math.pi * mid_r / rib_count) * 0.6
        
        for idx in range(rib_count):
            ang = 360.0 * idx / rib_count
            with BuildSketch(Plane.XY.rotated((0, 0, ang))):
                with Locations((mid_r, 0)):
                    RectangleRounded(pocket_thickness, pocket_w, radius=1.0)
            extrude(amount=adapter_width + 5.0, mode=Mode.SUBTRACT)

part = adapter.part
