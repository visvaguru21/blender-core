"""
ParamaCraft Parametric Twist Vase / Planter
Engine: build123d
"""

import math
from build123d import *

# Default / Injected parameter values
height = float(params.get("height", 90.0))
base_radius = float(params.get("base_radius", 30.0))
top_radius = float(params.get("top_radius", 40.0))
twist_angle = float(params.get("twist_angle", 45.0))
rib_count = int(params.get("rib_count", 8))
rib_depth = float(params.get("rib_depth", 3.5))
wall_thickness = float(params.get("wall_thickness", 2.4))
bottom_thickness = float(params.get("bottom_thickness", 3.0))

num_slices = 20
outer_wires = []
inner_wires = []

for i in range(num_slices + 1):
    t = i / float(num_slices)
    z = t * height
    cur_twist = math.radians(t * twist_angle)
    r_outer = base_radius + t * (top_radius - base_radius)
    r_inner = max(2.0, r_outer - wall_thickness)

    # Generate outer polygon points with wave ribs
    num_pts = rib_count * 6
    outer_pts = []
    inner_pts = []

    for p_idx in range(num_pts):
        angle = (2.0 * math.pi * p_idx / num_pts) + cur_twist
        # Rib wave modulation
        rib_mod = rib_depth * math.sin(rib_count * angle)
        
        ro = max(5.0, r_outer + rib_mod)
        ri = max(2.0, ro - wall_thickness)
        
        xo = ro * math.cos(angle)
        yo = ro * math.sin(angle)
        outer_pts.append((xo, yo, z))
        
        if z >= bottom_thickness:
            xi = ri * math.cos(angle)
            yi = ri * math.sin(angle)
            inner_pts.append((xi, yi, z))
        else:
            # Below bottom thickness, inner cavity stops at bottom_thickness
            xi = ri * math.cos(angle)
            yi = ri * math.sin(angle)
            inner_pts.append((xi, yi, bottom_thickness))

    outer_wire = Wire.make_polygon([Vector(*pt) for pt in outer_pts], close=True)
    outer_wires.append(outer_wire)
    
    if z >= bottom_thickness:
        inner_wire = Wire.make_polygon([Vector(*pt) for pt in inner_pts], close=True)
        inner_wires.append(inner_wire)

# Loft outer shape
outer_solid = Solid.make_loft(outer_wires)

# Loft inner cavity if valid
if len(inner_wires) >= 2:
    # Add top extension to guarantee clean subtraction
    top_t = inner_wires[-1]
    top_ext = top_t.translate((0, 0, 2.0))
    inner_wires_ext = inner_wires + [top_ext]
    inner_solid = Solid.make_loft(inner_wires_ext)
    vase = outer_solid - inner_solid
else:
    vase = outer_solid

part = vase
