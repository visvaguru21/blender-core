"""
ParamaCraft Parametric Threaded Jar / Container
Engine: build123d
"""

import math
from build123d import *

# Injected parameters
outer_radius = float(params.get("outer_radius", 24.0))
container_height = float(params.get("container_height", 35.0))
wall_thickness = float(params.get("wall_thickness", 2.2))
bottom_thickness = float(params.get("bottom_thickness", 2.4))
thread_pitch = float(params.get("thread_pitch", 3.0))
thread_length = float(params.get("thread_length", 8.0))
knurl_grip = bool(params.get("knurl_grip", True))

inner_radius = max(3.0, outer_radius - wall_thickness)
neck_radius = outer_radius - 1.0

with BuildPart() as jar:
    # Main cylindrical body
    with BuildSketch(Plane.XY):
        Circle(outer_radius)
    extrude(amount=container_height)
    
    # Outer grip ridges / knurling
    if knurl_grip:
        ridge_count = 20
        for idx in range(ridge_count):
            ang = 360.0 * idx / ridge_count
            with BuildSketch(Plane.XY.rotated((0, 0, ang))):
                with Locations((outer_radius, 0)):
                    Circle(0.8)
            extrude(amount=container_height - thread_length - 2.0, mode=Mode.ADD)
            
    # Hollow interior
    with BuildSketch(Plane.XY.offset(bottom_thickness)):
        Circle(inner_radius)
    extrude(amount=container_height + 5.0, mode=Mode.SUBTRACT)

part = jar.part
