"""Exact BREP examples completing the standalone solid vocabulary."""
from __future__ import annotations

import math
from build123d import Axis, Bezier, Edge, EllipticalCenterArc, Face, Line, Matrix, Plane, Sphere, Wire, revolve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepGProp import BRepGProp
from OCP.Geom import Geom_Hyperbola
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

SOLID_VARIANTS = {'draft-ellipsoid', 'draft-hyperboloid', 'draft-ovoid-solid', 'draft-onion-dome'}


def accurate_brep_volume(shape):
    # Affine sphere transforms produce rational B-spline faces. The default
    # mass integration loses about 0.04% on the ellipsoid example; use adaptive
    # span-aware integration so the measured record reflects its actual BREP.
    properties = GProp_GProps()
    error = BRepGProp.VolumePropertiesGK_s(shape.wrapped, properties, 1e-9, True, True)
    if error < 0 or error > 1e-7 or not math.isfinite(properties.Mass()):
        raise ValueError('Adaptive BREP volume integration did not reach the required accuracy')
    return properties.Mass()


def build_additional_solid(entry, p):
    if any(not math.isfinite(value) or value <= 0 for value in p.values()):
        raise ValueError(f"{entry['id']}: solid dimensions must be finite and positive")
    variant = entry['variant']
    if variant == 'draft-ellipsoid':
        rx, ry, rz = p['x diameter'] / 2, p['y diameter'] / 2, p['z diameter'] / 2
        shape = Sphere(1).transform_geometry(Matrix([[rx, 0, 0, 0], [0, ry, 0, 0], [0, 0, rz, 0], [0, 0, 0, 1]]))
        return shape, p
    if variant == 'draft-hyperboloid':
        waist, rim, height = p['waist diameter'] / 2, p['rim diameter'] / 2, p['height']
        if rim <= waist:
            raise ValueError(f"{entry['id']}: rim must be wider than waist")
        minor = height / 2 / math.sqrt((rim / waist)**2 - 1)
        axes = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, -1, 0), gp_Dir(1, 0, 0))
        curve = Geom_Hyperbola(axes, waist, minor)
        limit = math.asinh(height / (2 * minor))
        edge = Edge(BRepBuilderAPI_MakeEdge(curve, -limit, limit).Edge())
        lower, upper = (0, 0, -height / 2), (0, 0, height / 2)
        face = Face(Wire.combine([edge, Line(edge.end_point(), upper), Line(upper, lower), Line(lower, edge.start_point())])[0])
        return revolve(face, axis=Axis.Z), p
    if variant == 'draft-ovoid-solid':
        radius, lower, upper = p['equatorial diameter'] / 2, p['lower height'], p['upper height']
        if lower >= upper:
            raise ValueError(f"{entry['id']}: upper end must be longer than lower end for this ovoid")
        low_arc = Plane.XZ * EllipticalCenterArc((0, 0), radius, lower, start_angle=270, arc_size=90)
        high_arc = Plane.XZ * EllipticalCenterArc((0, 0), radius, upper, start_angle=0, arc_size=90)
        face = Face(Wire.combine([low_arc, high_arc, Line(high_arc.end_point(), low_arc.start_point())])[0])
        return revolve(face, axis=Axis.Z), p
    if variant == 'draft-onion-dome':
        base, maximum, height, shoulder = p['base diameter'] / 2, p['maximum diameter'] / 2, p['height'], p['shoulder height']
        if base >= maximum or shoulder >= height:
            raise ValueError(f"{entry['id']}: bulb must expand above its base and shoulder must be below apex")
        low = Bezier((base, 0, 0), (maximum, 0, 0), (maximum, 0, shoulder))
        high = Bezier((maximum, 0, shoulder), (maximum, 0, shoulder + (height - shoulder) / 3),
                      (maximum / 2, 0, shoulder + 2 * (height - shoulder) / 3), (0, 0, height))
        face = Face(Wire.combine([low, high, Line(high.end_point(), (0, 0, 0)), Line((0, 0, 0), low.start_point())])[0])
        return revolve(face, axis=Axis.Z), p
    raise ValueError(f"Unknown solid: {variant}")
