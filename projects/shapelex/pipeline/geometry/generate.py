#!/usr/bin/env python3
"""Build and independently measure the supported ShapeLex CAD examples.

The pipeline emits measured BREP/STL artifacts; plate generation can use the
corresponding deterministic Blender render when its mask and anchors exist.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import trimesh
import yaml
from build123d import Align, Axis, Box, CenterArc, Circle, Compound, Cone, ConvexPolyhedron, Cylinder, EllipticalCenterArc, Face, GeomType, Helix, Line, Plane, Polygon, Pos, Rectangle, RectangleRounded, RegularPolygon, Rot, Solid, Sphere, Torus, Vertex, Wire, chamfer, extrude, fillet, loft, revolve, sweep
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopoDS import TopoDS
from OCP.TopExp import TopExp_Explorer
from artifact_identity import geometry_record_is_current, geometry_source_sha256, render_record_is_current, write_json_if_changed
from assembly_contract import assembly_measurements
from geometry_manifest import build_manifest
from section_profiles import SECTION_VARIANTS, build_section
from additional_solids import SOLID_VARIANTS, accurate_brep_volume, build_additional_solid
from additional_slots import SLOT_VARIANTS, build_additional_slot
from additional_protrusions import PROTRUSION_VARIANTS, build_additional_protrusion
from additional_holes import HOLE_VARIANTS, build_additional_hole
from additional_recesses import RECESS_VARIANTS, build_additional_recess
from helical_threads import THREAD_VARIANTS, build_thread
from retention_features import RETENTION_VARIANTS, build_retention
from assembly_fits import FIT_VARIANTS, build_fit
from mechanical_joints import JOINT_VARIANTS, build_joint
from handle_profiles import HANDLE_VARIANTS, build_handle
from pattern_layouts import PATTERN_VARIANTS, build_pattern
from surface_patches import SURFACE_VARIANTS, build_surface
from construction_operations import OPERATION_VARIANTS, build_operation
from additional_shapes import SHAPE_VARIANTS, build_additional_shape
from curved_regions import REGION_VARIANTS, build_curved_region
from polygon_regions import POLYGON_VARIANTS, build_polygon_region
from organic_regions import ORGANIC_VARIANTS, build_organic_region
from architecture_profiles import ARCHITECTURE_PROFILE_VARIANTS, build_molding_profile
from enclosure_features import ENCLOSURE_VARIANTS, build_enclosure_feature
from architectural_details import ARCHITECTURAL_DETAIL_VARIANTS, build_architectural_detail
from machining_features import MACHINING_VARIANTS, build_machining_feature
from furniture_features import FURNITURE_VARIANTS, build_furniture_feature
from joinery_features import JOINERY_VARIANTS, build_joinery
from power_transmission import POWER_VARIANTS, build_power_transmission
from sheetmetal_features import SHEET_VARIANTS, build_sheet_feature
from spring_features import SPRING_VARIANTS, build_spring
from edge_corner_features import EDGE_VARIANTS, CORNER_VARIANTS, build_edge, build_corner
from deformation_features import DEFORMATION_VARIANTS, build_deformation
from weld_features import WELD_VARIANTS, build_weld
from print3d_features import PRINT_VARIANTS, build_print_feature
from molding_casting import MOLD_VARIANTS, build_mold_feature
from specialty_features import FREEFORM_VARIANTS, JEWELRY_VARIANTS, TEXTURE_VARIANTS, build_freeform, build_jewelry, build_texture

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "pipeline" / "output" / "geometry"
SUPPORTED = {
    "through", "blind", "counterbore", "countersink", "spotface", "draft-bore", "draft-stepped-hole", "draft-tapered-hole", "draft-clearance-hole", "draft-pilot-hole", "draft-reamed-hole", "draft-slot", "draft-through-slot", "draft-blind-slot", "draft-open-ended-slot", "draft-rectangular-cutout", "draft-rounded-rectangular-cutout", "draft-u-notch", "draft-v-notch", "draft-keyhole-slot", "draft-dovetail-slot",
    "rounded-rectangle", "stadium", "capsule", "prism", "tetrahedron", "hexahedron", "octahedron", "dodecahedron", "icosahedron", "truncated-tetrahedron", "cuboctahedron", "truncated-cube", "truncated-octahedron", "rhombicuboctahedron", "truncated-icosahedron", "icosidodecahedron", "rhombic-dodecahedron", "triakis-tetrahedron", "antiprism", "bipyramid", "trapezohedron", "geodesic-sphere", "geodesic-dome", "low-poly-faceted-solid", "trapezoid", "annulus",
    "i-section", "t-section", "channel", "angle", "frustum", "torus", "capsule", "snub-cube",
    "bevel", "chamfer", "fillet", "bullnose", "boss", "rib", "gusset", "pocket", "groove",
    "linear", "circular", "keyway", "t-slot", "bezel", "bezel-setting", "flange", "lip", "weld",
    "helix", "spring", "draft-compression-spring", "taper", "draft-angle", "thicken", "face-offset", "snap-fit", "arch", "twist", "elephant-foot", "dovetail", "rack-pinion",
    "draft-cube", "draft-cuboid", "draft-chamfered-box", "draft-cylinder", "draft-tube", "draft-cone", "draft-sphere",
    "draft-hemisphere", "draft-truncated-pyramid", "draft-hexagonal-prism",
    "draft-rounded-box", "draft-square-edge", "draft-eased-edge", "draft-half-bullnose", "draft-cove", "draft-lipped-edge", "draft-waterfall-edge", "draft-mitered-edge", "draft-stepped-edge", "draft-drip-edge", "draft-outside-corner-radius", "draft-dog-bone-relief", "draft-magnet-pocket", "draft-counter-recess", "draft-trench", "draft-collar", "draft-shoulder", "draft-dome", "draft-bump", "draft-rim", "draft-web", "draft-step", "draft-plinth", "draft-hex-head-bolt", "draft-hex-nut", "draft-flat-washer", "draft-socket-head-cap-screw", "draft-button-head-screw", "draft-flat-head-screw", "draft-square-nut", "draft-fender-washer", "draft-flange-nut",
    "draft-square-pyramid", "draft-wedge", "draft-stepped-cylinder", "draft-triangular-pyramid", "draft-spherical-cap", "draft-spherical-sector", "draft-bicone", "draft-cylinder-with-domed-end", "draft-oblique-cylinder", "draft-spherical-zone", "draft-prolate-spheroid", "draft-oblate-spheroid", "draft-oblique-cone", "draft-oblique-prism", "draft-spherical-shell", "draft-stadium-solid", "draft-rounded-cylinder", "draft-partial-torus", "draft-lens", "draft-obelisk", "draft-barrel", "draft-helical-coil", "stellated-octahedron", "draft-standoff", "draft-screw-boss", "draft-pin", "draft-post", "draft-pad", "draft-tab", "draft-open-pocket", "draft-stepped-pocket", "draft-face-groove", "draft-v-groove", "draft-square-groove", "draft-dovetail-groove", "draft-clipped-corner", "draft-notched-corner", "draft-beveled-corner-3d", "draft-chamfered-vertex", "draft-stepped-shaft", "draft-d-flat", "draft-double-d-shaft", "draft-keyseat", "draft-parallel-key", "draft-hex-shaft", "draft-hollow-shaft", "draft-flexure-hinge", "draft-parallel-flexure", "draft-cantilever-spring", "gear", "draft-rack", "draft-bearing-seat", "draft-pillow-block", "draft-bushing", "draft-shaft-collar", "draft-teardrop-hole", "draft-captive-nut-pocket", "draft-lightening-hole", "draft-flanged-hole", "draft-drill-point", "draft-heat-set-insert-boss", "draft-o-ring-groove", "draft-retaining-ring-groove",
    "draft-inside-corner-radius", "draft-radiused-notch", "draft-reverse-corner-radius",
}
SUPPORTED |= HANDLE_VARIANTS | PATTERN_VARIANTS
SUPPORTED |= SECTION_VARIANTS
SUPPORTED |= SOLID_VARIANTS
SUPPORTED |= SLOT_VARIANTS
SUPPORTED |= PROTRUSION_VARIANTS | HOLE_VARIANTS
SUPPORTED |= RECESS_VARIANTS | THREAD_VARIANTS | SHAPE_VARIANTS | REGION_VARIANTS | POLYGON_VARIANTS
SUPPORTED |= ORGANIC_VARIANTS
SUPPORTED |= RETENTION_VARIANTS
SUPPORTED |= FIT_VARIANTS
SUPPORTED |= JOINT_VARIANTS
SUPPORTED |= SURFACE_VARIANTS
SUPPORTED |= OPERATION_VARIANTS
SUPPORTED |= ARCHITECTURE_PROFILE_VARIANTS
SUPPORTED |= ENCLOSURE_VARIANTS
SUPPORTED |= ARCHITECTURAL_DETAIL_VARIANTS
SUPPORTED |= MACHINING_VARIANTS
SUPPORTED |= FURNITURE_VARIANTS
SUPPORTED |= JOINERY_VARIANTS
SUPPORTED |= POWER_VARIANTS
SUPPORTED |= SHEET_VARIANTS
SUPPORTED |= SPRING_VARIANTS
SUPPORTED |= EDGE_VARIANTS | CORNER_VARIANTS
SUPPORTED |= DEFORMATION_VARIANTS
SUPPORTED |= WELD_VARIANTS
SUPPORTED |= PRINT_VARIANTS
SUPPORTED |= MOLD_VARIANTS
SUPPORTED |= FREEFORM_VARIANTS | JEWELRY_VARIANTS | TEXTURE_VARIANTS


def dims(entry: dict) -> dict[str, float]:
    result = {}
    for dimension in entry["sampleDims"]:
        label = str(dimension["label"]).strip().casefold()
        raw = dimension["value"]
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"{entry['id']}: {label} must be numeric")
        value = float(raw)
        unit = dimension["unit"]
        if not label or label in result:
            raise ValueError(f"{entry['id']}: empty or duplicate dimension label {label!r}")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{entry['id']}: {label} must be positive and finite")
        if unit not in {"mm", "deg", "count", "none"}:
            raise ValueError(f"{entry['id']}: unsupported dimension unit {unit!r}")
        result[label] = value
    if not result:
        raise ValueError(f"{entry['id']}: geometry requires explicit dimensions")
    return result


def valid_render_records(render_records: dict, geometry_records: list[dict], output: Path = OUTPUT) -> dict:
    """Keep render evidence only when source mesh, passes, camera and bounds match."""
    current_by_id = {record["id"]: record for record in geometry_records}
    valid = {}
    for entry_id, render in render_records.items():
        record = current_by_id.get(entry_id)
        if not record:
            continue
        render_root = output / entry_id
        if not render_record_is_current(render, record, render_root):
            continue
        anchors = json.loads((render_root / render["anchors"]).read_text())
        anchor_bounds = np.asarray(anchors.get("meshBoundsMm", []))
        if anchor_bounds.shape != (2, 3) or not np.issubdtype(anchor_bounds.dtype, np.number):
            continue
        if not np.isfinite(anchor_bounds).all() or np.max(np.abs(anchor_bounds - np.asarray(record["brepBoundsMm"]))) > 0.05:
            continue
        valid[entry_id] = render
    return valid


def platonic_vertices(variant: str, edge: float) -> list[tuple[float, float, float]]:
    """Return centered vertices of a regular Platonic solid at the given edge."""
    if variant == "tetrahedron":
        points = [(x, y, z) for x, y, z in itertools.product((-1.0, 1.0), repeat=3) if x * y * z > 0]
    elif variant == "octahedron":
        points = [(s, 0.0, 0.0) for s in (-1.0, 1.0)] + [(0.0, s, 0.0) for s in (-1.0, 1.0)] + [(0.0, 0.0, s) for s in (-1.0, 1.0)]
    elif variant == "icosahedron":
        phi = (1 + math.sqrt(5)) / 2
        points = [(0.0, y, z * phi) for y, z in itertools.product((-1.0, 1.0), repeat=2)]
        points += [(x, y * phi, 0.0) for x, y in itertools.product((-1.0, 1.0), repeat=2)]
        points += [(x * phi, 0.0, z) for x, z in itertools.product((-1.0, 1.0), repeat=2)]
    elif variant == "dodecahedron":
        phi = (1 + math.sqrt(5)) / 2
        inv_phi = 1 / phi
        points = [(x, y, z) for x, y, z in itertools.product((-1.0, 1.0), repeat=3)]
        points += [(0.0, y * inv_phi, z * phi) for y, z in itertools.product((-1.0, 1.0), repeat=2)]
        points += [(x * inv_phi, y * phi, 0.0) for x, y in itertools.product((-1.0, 1.0), repeat=2)]
        points += [(x * phi, 0.0, z * inv_phi) for x, z in itertools.product((-1.0, 1.0), repeat=2)]
    else:
        raise ValueError(f"Unknown Platonic solid: {variant}")
    min_edge = min(
        math.dist(a, b)
        for i, a in enumerate(points)
        for b in points[i + 1 :]
        if math.dist(a, b) > 1e-8
    )
    scale = edge / min_edge
    return [(x * scale, y * scale, z * scale) for x, y, z in points]


def unique_points(points: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    # Quantize only the deduplication key. Rounding the coordinates themselves
    # breaks coplanar pentagons into artificial facets during OCC cleanup.
    unique = {}
    for point in points:
        unique.setdefault(tuple(round(v, 8) for v in point), tuple(float(v) for v in point))
    return [unique[key] for key in sorted(unique)]


def minimum_edge(points: list[tuple[float, float, float]]) -> float:
    return min(math.dist(a, b) for i, a in enumerate(points) for b in points[i + 1:] if math.dist(a, b) > 1e-8)


def spheroid(equatorial_diameter: float, polar_diameter: float):
    """Revolve an exact half-ellipse around its polar axis."""
    equatorial_radius = equatorial_diameter / 2
    polar_radius = polar_diameter / 2
    arc = Plane.XZ * EllipticalCenterArc(
        (0, 0), equatorial_radius, polar_radius, start_angle=90, arc_size=180
    )
    profile = Face(Wire.combine([arc, Line(arc.end_point(), arc.start_point())])[0])
    return revolve(profile, axis=Axis.Z)


def scale_to_edge(points: list[tuple[float, float, float]], edge: float) -> list[tuple[float, float, float]]:
    scale = edge / minimum_edge(points)
    return [(x * scale, y * scale, z * scale) for x, y, z in points]


def edge_midpoints(points: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    edge = minimum_edge(points)
    return unique_points([
        tuple((a[k] + b[k]) / 2 for k in range(3))
        for i, a in enumerate(points) for b in points[i + 1:]
        if abs(math.dist(a, b) - edge) < edge * 1e-5
    ])


def truncated_vertices(points: list[tuple[float, float, float]], fraction: float = 1 / 3) -> list[tuple[float, float, float]]:
    edge = minimum_edge(points)
    result = []
    for i, a in enumerate(points):
        for b in points[i + 1:]:
            if abs(math.dist(a, b) - edge) >= edge * 1e-5:
                continue
            result.append(tuple(a[k] * (1-fraction) + b[k] * fraction for k in range(3)))
            result.append(tuple(b[k] * (1-fraction) + a[k] * fraction for k in range(3)))
    return unique_points(result)


def polyhedron_vertices(variant: str, edge: float) -> list[tuple[float, float, float]]:
    """Build centered vertex sets for the reviewed polyhedron family."""
    cube = list(itertools.product((-1.0, 1.0), repeat=3))
    if variant == "hexahedron":
        return scale_to_edge(cube, edge)
    if variant in {"truncated-tetrahedron", "truncated-cube", "truncated-octahedron", "truncated-icosahedron"}:
        base = {
            "truncated-tetrahedron": platonic_vertices("tetrahedron", 1),
            "truncated-cube": cube,
            "truncated-octahedron": platonic_vertices("octahedron", 1),
            "truncated-icosahedron": platonic_vertices("icosahedron", 1),
        }[variant]
        fraction = 1 / (2 + math.sqrt(2)) if variant == "truncated-cube" else 1 / 3
        return scale_to_edge(truncated_vertices(base, fraction), edge)
    if variant == "cuboctahedron":
        return scale_to_edge(edge_midpoints(cube), edge)
    if variant == "rhombicuboctahedron":
        points = unique_points([
            tuple(signs[k] * perm[k] for k in range(3))
            for perm in set(itertools.permutations((1.0, 1.0, 1 + math.sqrt(2))))
            for signs in itertools.product((-1.0, 1.0), repeat=3)
        ])
        return scale_to_edge(points, edge)
    if variant == "snub-cube":
        t = 1.8
        for _ in range(12):
            t -= (t**3 - t**2 - t - 1) / (3 * t**2 - 2 * t - 1)
        base = (1.0, 1 / t, t)
        points = []
        # The 24 proper signed permutations preserve one handedness.
        for perm in itertools.permutations(range(3)):
            parity = (-1) ** sum(perm[i] > perm[j] for i in range(3) for j in range(i + 1, 3))
            for signs in itertools.product((-1, 1), repeat=3):
                if math.prod(signs) == parity:
                    points.append(tuple(signs[k] * base[perm[k]] for k in range(3)))
        return scale_to_edge(unique_points(points), edge)
    if variant == "icosidodecahedron":
        return scale_to_edge(edge_midpoints(platonic_vertices("dodecahedron", 1)), edge)
    if variant == "rhombic-dodecahedron":
        points = [(x, y, z) for x, y, z in itertools.product((-1.0, 1.0), repeat=3)]
        points += [(2.0, 0, 0), (-2.0, 0, 0), (0, 2.0, 0), (0, -2.0, 0), (0, 0, 2.0), (0, 0, -2.0)]
        return scale_to_edge(points, edge)
    if variant == "triakis-tetrahedron":
        base = platonic_vertices("tetrahedron", edge)
        face_centers = []
        for face in itertools.combinations(base, 3):
            if all(abs(math.dist(a, b) - edge) < edge * 1e-5 for a, b in itertools.combinations(face, 2)):
                center = tuple(sum(point[k] for point in face) / 3 for k in range(3))
                # For a regular tetrahedron the centroid is e/(2*sqrt(6))
                # from the origin; placing the peak five times farther out
                # gives each peak-to-base-vertex edge the same length as e.
                face_centers.append(tuple(v * 5.0 for v in center))
        return unique_points(base + face_centers)
    if variant in {"antiprism", "bipyramid"}:
        sides = 6
        radius = edge / (2 * math.sin(math.pi / sides)) if variant == "antiprism" else edge * 0.62
        points = []
        if variant == "antiprism":
            layer = math.sqrt(max(0.0, edge**2 - (2 * radius * math.sin(math.pi / (2*sides)))**2))
            for i in range(sides):
                a = 2 * math.pi * i / sides
                b = a + math.pi / sides
                points += [(radius*math.cos(a),radius*math.sin(a),layer/2),(radius*math.cos(b),radius*math.sin(b),-layer/2)]
        else:
            layer = math.sqrt(edge**2 - radius**2)
            points += [(0,0,layer),(0,0,-layer)]
            points += [(radius*math.cos(2*math.pi*i/sides),radius*math.sin(2*math.pi*i/sides),0) for i in range(sides)]
        return scale_to_edge(unique_points(points), edge)
    if variant == "trapezohedron":
        # Polar dual of a regular pentagonal antiprism: each supporting
        # face plane n.p + d = 0 gives the dual vertex -n/d.
        from scipy.spatial import ConvexHull
        radius = 1 / (2 * math.sin(math.pi / 5))
        height = math.sqrt(1 - (2 * radius * math.sin(math.pi / 10))**2)
        antiprism = []
        for i in range(5):
            a, b = 2 * math.pi * i / 5, 2 * math.pi * i / 5 + math.pi / 5
            antiprism += [(radius * math.cos(a), radius * math.sin(a), height / 2),
                          (radius * math.cos(b), radius * math.sin(b), -height / 2)]
        points = [tuple(-plane[:3] / plane[3]) for plane in ConvexHull(antiprism).equations]
        return scale_to_edge(unique_points(points), edge)
    if variant in {"geodesic-sphere", "geodesic-dome", "low-poly-faceted-solid"}:
        mesh = trimesh.creation.icosphere(subdivisions=1 if variant != "low-poly-faceted-solid" else 0, radius=1)
        points = [tuple(map(float, point)) for point in mesh.vertices]
        if variant == "geodesic-dome":
            # Clip the same measured geodesic sphere at its equator. Keep
            # its edge scale; artificial near-duplicate rim points previously
            # made the dome hundreds of millimetres larger than its sphere.
            scale = edge / minimum_edge(points)
            clipped = [point for point in points if point[2] >= 0]
            for i, j in mesh.edges_unique:
                a, b = points[i], points[j]
                if a[2] * b[2] < 0:
                    t = -a[2] / (b[2] - a[2])
                    clipped.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), 0.0))
            return [tuple(v * scale for v in point) for point in unique_points(clipped)]
        if variant == "low-poly-faceted-solid":
            points = [(x, y, z * 0.72) for x, y, z in points]
        return scale_to_edge(unique_points(points), edge)
    raise ValueError(f"No vertex builder for polyhedron {variant}")


def build(entry: dict):
    """Return a build123d solid and parameter values for a supported entry."""
    if entry["variant"] not in SUPPORTED:
        raise ValueError(f"No reviewed geometry builder for {entry['id']} ({entry['variant']})")
    p = dims(entry)
    variant = entry["variant"]
    if variant in RETENTION_VARIANTS:
        return build_retention(entry, p)
    if variant in FIT_VARIANTS:
        return build_fit(entry, p)
    if variant in JOINT_VARIANTS:
        return build_joint(entry, p)
    if variant in SURFACE_VARIANTS:
        return build_surface(entry, p)
    if variant in OPERATION_VARIANTS:
        return build_operation(entry, p)
    if variant in ARCHITECTURE_PROFILE_VARIANTS:
        return build_molding_profile(entry, p)
    if variant in ENCLOSURE_VARIANTS:
        return build_enclosure_feature(entry, p)
    if variant in ARCHITECTURAL_DETAIL_VARIANTS:
        return build_architectural_detail(entry, p)
    if variant in MACHINING_VARIANTS:
        return build_machining_feature(entry, p)
    if variant in FURNITURE_VARIANTS:
        return build_furniture_feature(entry, p)
    if variant in JOINERY_VARIANTS:
        return build_joinery(entry, p)
    if variant in POWER_VARIANTS:
        return build_power_transmission(entry, p)
    if variant in SHEET_VARIANTS:
        return build_sheet_feature(entry, p)
    if variant in SPRING_VARIANTS:
        return build_spring(entry, p)
    if variant in EDGE_VARIANTS:
        return build_edge(entry, p)
    if variant in CORNER_VARIANTS:
        return build_corner(entry, p)
    if variant in DEFORMATION_VARIANTS:
        return build_deformation(entry, p)
    if variant in WELD_VARIANTS:
        return build_weld(entry, p)
    if variant in PRINT_VARIANTS:
        return build_print_feature(entry, p)
    if variant in MOLD_VARIANTS:
        return build_mold_feature(entry, p)
    if variant in FREEFORM_VARIANTS:
        return build_freeform(entry, p)
    if variant in JEWELRY_VARIANTS:
        return build_jewelry(entry, p)
    if variant in TEXTURE_VARIANTS:
        return build_texture(entry, p)
    if variant == "elephant-foot":
        # The compensated first layer is inset from the nominal upper body.
        width, depth, height = 40.0, 30.0, 10.0
        inset, layer_height = p["inset"], p["first-layer height"]
        if inset <= 0 or inset >= min(width, depth) / 2 or layer_height <= 0 or layer_height >= height:
            raise ValueError(f"{entry['id']}: compensation inset and first-layer height must fit the coupon")
        # Turn the coupon upside down in its fixture so the compensated layer
        # faces the fixed isometric camera and remains visible on the plate.
        body = Box(width, depth, height - layer_height,
                   align=(Align.CENTER, Align.CENTER, Align.MIN))
        compensated_layer = Pos(0, 0, height - layer_height) * Box(
            width - 2 * inset, depth - 2 * inset, layer_height,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        return body + compensated_layer, {**p, "coupon width": width, "coupon depth": depth, "coupon height": height}
    if variant == "dovetail":
        # Two timber coupons meet on an x-normal plane. The male tail is wider
        # at its tip; a dimension-bound matching socket retains 0.2 mm clearance.
        width, angle = p["width"], math.radians(p["angle"])
        depth, thickness, board_length, board_width = 12.0, 12.0, 24.0, 40.0
        tip_width = width + 2 * depth * math.tan(angle)
        if width <= 0 or angle <= 0 or angle >= math.radians(30) or tip_width + 0.4 >= board_width:
            raise ValueError(f"{entry['id']}: dovetail width and angle must fit the board stock")
        male_outline = Polygon((0, -width/2), (depth, -tip_width/2),
                               (depth, tip_width/2), (0, width/2))
        male_tongue = extrude(male_outline, amount=thickness)
        first_board = Pos(-board_length/2, 0, 0) * Box(
            board_length, board_width, thickness,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        male_board = first_board + male_tongue
        second_board = Pos(board_length/2 + 0.2, 0, 0) * Box(
            board_length, board_width, thickness,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        socket_outline = Polygon((-0.1, -(width + 0.2)/2),
                                 (depth + 0.1, -(tip_width + 0.2)/2),
                                 (depth + 0.1, (tip_width + 0.2)/2),
                                 (-0.1, (width + 0.2)/2))
        socket = Pos(0, 0, -1) * extrude(socket_outline, amount=thickness + 2)
        female_board = second_board - socket
        return Compound(children=[male_board, female_board]), {
            **p, "tail depth": depth, "tail tip width": tip_width,
            "board length": board_length, "board width": board_width,
            "board thickness": thickness, "fit clearance": 0.2,
        }
    if variant == "rack-pinion":
        module, tooth_count = p["module"], int(p["pinion teeth"])
        if module <= 0 or tooth_count < 8 or tooth_count > 40 or tooth_count != p["pinion teeth"]:
            raise ValueError(f"{entry['id']}: module must be positive and pinion teeth must be an integer from 8 to 40")
        pressure = math.radians(20)
        pitch_radius = module * tooth_count / 2
        base_radius = pitch_radius * math.cos(pressure)
        outer_radius = pitch_radius + module
        root_radius = pitch_radius - 1.25 * module
        pitch_angle = 2 * math.pi / tooth_count
        pitch_half = math.pi / (2 * tooth_count)
        involute_pitch = math.tan(pressure) - pressure
        base_half = pitch_half + involute_pitch
        root_half = base_half + 0.025

        def polar(radius, angle):
            return (radius * math.cos(angle), radius * math.sin(angle))

        def involute_angle(radius):
            alpha = math.acos(min(1.0, base_radius / radius))
            return pitch_half + involute_pitch - (math.tan(alpha) - alpha)

        outline = []
        tooth_phase = -math.pi / 2 + pitch_angle / 2
        for tooth in range(tooth_count):
            center = tooth_phase + tooth * pitch_angle
            cell_start, cell_end = center - pitch_angle/2, center + pitch_angle/2
            for i in range(4):
                angle = cell_start + (center - root_half - cell_start) * i / 3
                outline.append(polar(root_radius, angle))
            outline.append(polar(root_radius, center - root_half))
            outline.append(polar(base_radius, center - base_half))
            radii = [base_radius + (outer_radius - base_radius) * i / 8 for i in range(9)]
            for radius in radii[1:]:
                outline.append(polar(radius, center - involute_angle(radius)))
            tip_half = involute_angle(outer_radius)
            for i in range(1, 5):
                outline.append(polar(outer_radius, center - tip_half + 2 * tip_half * i / 4))
            for radius in reversed(radii[:-1]):
                outline.append(polar(radius, center + involute_angle(radius)))
            outline.append(polar(root_radius, center + root_half))
            for i in range(1, 4):
                angle = center + root_half + (cell_end - center - root_half) * i / 3
                outline.append(polar(root_radius, angle))
        pinion = extrude(Polygon(*outline, align=None), amount=4 * module)

        # Standard rack proportions: addendum m, dedendum 1.25m, 20° flanks.
        rack_pitch = math.pi * module
        rack_teeth = 9
        rack_root_y = -pitch_radius - 1.25 * module
        tooth_root_width = module * math.pi / 2 + 2 * 1.25 * module * math.tan(pressure) - 0.1
        tooth_tip_width = module * math.pi / 2 - 2 * module * math.tan(pressure) - 0.1
        rack_length = (rack_teeth - 1) * rack_pitch + tooth_root_width
        face_width = 4 * module
        rack_body_height = 4 * module
        rack = Pos(0, rack_root_y - rack_body_height/2, 0) * Box(
            rack_length, rack_body_height, face_width,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        for index in range(rack_teeth):
            x = (index - (rack_teeth - 1) / 2) * rack_pitch
            profile = Polygon(
                (x - tooth_root_width/2, rack_root_y - 0.01),
                (x + tooth_root_width/2, rack_root_y - 0.01),
                (x + tooth_tip_width/2, -pitch_radius + module),
                (x - tooth_tip_width/2, -pitch_radius + module),
                align=None,
            )
            rack += extrude(profile, amount=face_width)
        return Compound(children=[pinion, rack]), {
            **p, "pressure angle": 20.0, "pitch diameter": 2 * pitch_radius,
            "base diameter": 2 * base_radius, "outside diameter": 2 * outer_radius,
            "root diameter": 2 * root_radius, "rack pitch": rack_pitch,
            "rack tooth count": rack_teeth, "face width": face_width,
            "rack length": rack_length, "rack tip clearance": 0.1,
            "rack body height": rack_body_height, "tooth fusion overlap": 0.01,
            "rack root y": rack_root_y, "rack tip y": -pitch_radius + module,
            "rack tooth root width": tooth_root_width, "rack tooth tip width": tooth_tip_width,
        }
    if variant in REGION_VARIANTS:
        return build_curved_region(entry, p)
    if variant in POLYGON_VARIANTS:
        return build_polygon_region(entry, p)
    if variant in ORGANIC_VARIANTS:
        return build_organic_region(entry, p)
    if variant in SHAPE_VARIANTS:
        return build_additional_shape(entry, p)
    if variant in PATTERN_VARIANTS:
        return build_pattern(entry, p)
    if variant in HANDLE_VARIANTS:
        return build_handle(entry, p)
    if variant in THREAD_VARIANTS:
        return build_thread(entry, p)
    if variant in SECTION_VARIANTS:
        return build_section(entry, p)
    if variant in SOLID_VARIANTS:
        return build_additional_solid(entry, p)
    if variant in SLOT_VARIANTS:
        return build_additional_slot(entry, p)
    if variant in PROTRUSION_VARIANTS:
        return build_additional_protrusion(entry, p)
    if variant in HOLE_VARIANTS:
        return build_additional_hole(entry, p)
    if variant in RECESS_VARIANTS:
        return build_additional_recess(entry, p)
    primitive_dimensions = {
        "draft-cube": ("edge",),
        "draft-cuboid": ("width", "depth", "height"),
        "draft-cylinder": ("diameter", "height"),
        "draft-tube": ("outer diameter", "inner diameter", "length"),
        "draft-cone": ("base diameter", "height"),
        "draft-sphere": ("diameter",),
        "draft-hemisphere": ("diameter",),
        "draft-truncated-pyramid": ("base width", "top width", "height"),
        "draft-hexagonal-prism": ("across corners", "length"),
        "draft-rounded-box": ("length", "width", "height", "radius"),
        "draft-square-edge": ("length", "width", "height"),
        "draft-eased-edge": ("length", "width", "height", "radius"),
        "draft-half-bullnose": ("length", "width", "height", "radius"),
        "draft-cove": ("length", "width", "height", "radius"),
        "draft-lipped-edge": ("length", "width", "thickness", "lip height", "lip thickness"),
        "draft-waterfall-edge": ("length", "top depth", "top thickness", "drop", "edge thickness"),
        "draft-mitered-edge": ("length", "width", "height", "chamfer width"),
        "draft-stepped-edge": ("length", "width", "height", "step width", "first step depth", "second step depth"),
        "draft-drip-edge": ("length", "width", "height", "groove radius"),
        "draft-outside-corner-radius": ("radius", "plate width", "plate height", "plate thickness"),
        "draft-dog-bone-relief": ("notch length", "notch width", "relief radius", "plate width", "plate height", "plate thickness"),
        "draft-chamfered-box": ("length", "width", "height", "chamfer"),
        "draft-square-pyramid": ("base width", "height"),
        "draft-wedge": ("length", "width", "height"),
        "draft-stepped-cylinder": ("base diameter", "base height", "upper diameter", "upper height"),
        "draft-triangular-pyramid": ("base leg", "height"),
        "draft-spherical-cap": ("sphere radius", "cap height"),
        "draft-spherical-sector": ("sphere radius", "sector angle"),
        "draft-bicone": ("diameter", "cone height"),
        "draft-cylinder-with-domed-end": ("diameter", "straight length", "dome height"),
        "draft-oblique-cylinder": ("diameter", "vertical rise", "axis offset"),
        "draft-spherical-zone": ("sphere radius", "zone height", "zone center offset"),
        "draft-prolate-spheroid": ("equatorial diameter", "polar diameter"),
        "draft-oblate-spheroid": ("equatorial diameter", "polar diameter"),
        "draft-oblique-cone": ("base diameter", "height", "apex offset"),
        "draft-oblique-prism": ("base leg x", "base leg y", "vertical rise", "axis offset"),
        "draft-spherical-shell": ("outer diameter", "wall thickness"),
        "draft-stadium-solid": ("overall length", "width", "depth"),
        "draft-rounded-cylinder": ("diameter", "length", "edge radius"),
        "draft-partial-torus": ("major radius", "tube radius", "sweep angle"),
        "draft-lens": ("sphere diameter", "center spacing"),
        "draft-obelisk": ("base width", "shaft width", "shaft height", "pyramid height"),
        "draft-barrel": ("overall length", "end diameter", "maximum diameter"),
        "draft-helical-coil": ("coil diameter", "wire diameter", "pitch", "turns"),
        "draft-bore": ("diameter", "plate width", "plate height", "plate thickness"),
        "draft-stepped-hole": ("upper diameter", "lower diameter", "upper depth", "plate width", "plate height", "plate thickness"),
        "draft-tapered-hole": ("top diameter", "bottom diameter", "plate width", "plate height", "plate thickness"),
        "draft-clearance-hole": ("diameter", "plate width", "plate height", "plate thickness"),
        "draft-pilot-hole": ("diameter", "depth", "plate width", "plate height", "plate thickness"),
        "draft-reamed-hole": ("diameter", "plate width", "plate height", "plate thickness"),
        "draft-open-ended-slot": ("overall length", "width", "plate width", "plate height", "plate thickness"),
        "draft-rectangular-cutout": ("length", "width", "plate width", "plate height", "plate thickness"),
        "draft-rounded-rectangular-cutout": ("length", "width", "radius", "plate width", "plate height", "plate thickness"),
        "draft-u-notch": ("notch width", "notch depth", "plate width", "plate height", "plate thickness"),
        "draft-v-notch": ("notch width", "notch depth", "plate width", "plate height", "plate thickness"),
        "draft-keyhole-slot": ("hole diameter", "slot width", "slot length", "plate width", "plate height", "plate thickness"),
        "draft-dovetail-slot": ("groove length", "top width", "bottom width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-magnet-pocket": ("diameter", "depth", "plate width", "plate height", "plate thickness"),
        "draft-counter-recess": ("outer diameter", "inner diameter", "outer depth", "additional depth", "plate width", "plate height", "plate thickness"),
        "draft-trench": ("length", "width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-collar": ("outer diameter", "inner diameter", "height"),
        "draft-shoulder": ("base diameter", "upper diameter", "base length", "upper length"),
        "draft-dome": ("radius", "plate width", "plate height", "plate thickness"),
        "draft-bump": ("radius", "plate width", "plate height", "plate thickness"),
        "draft-rim": ("outer diameter", "inner diameter", "height", "plate width", "plate height", "plate thickness"),
        "draft-web": ("length", "thickness", "height", "plate width", "plate height", "plate thickness"),
        "draft-step": ("width", "depth", "height", "plate width", "plate height", "plate thickness"),
        "draft-plinth": ("base width", "base depth", "base height", "upper width", "upper depth", "upper height"),
        "draft-hex-head-bolt": ("nominal diameter", "shank length", "head across flats", "head height"),
        "draft-hex-nut": ("across flats", "bore diameter", "thickness"),
        "draft-flat-washer": ("outer diameter", "inner diameter", "thickness"),
        "draft-socket-head-cap-screw": ("nominal diameter", "shank length", "head diameter", "head height", "socket across flats", "socket depth"),
        "draft-button-head-screw": ("nominal diameter", "shank length", "head diameter", "head height"),
        "draft-flat-head-screw": ("nominal diameter", "shank length", "head diameter", "head height"),
        "draft-square-nut": ("across flats", "bore diameter", "thickness"),
        "draft-fender-washer": ("outer diameter", "inner diameter", "thickness"),
        "draft-flange-nut": ("across flats", "bore diameter", "flange diameter", "flange thickness", "hex height"),
        "draft-stepped-shaft": ("large diameter", "small diameter", "large length", "small length", "overall length"),
        "draft-d-flat": ("diameter", "flat depth", "length"),
        "draft-double-d-shaft": ("diameter", "flat depth", "length"),
        "draft-keyseat": ("shaft diameter", "slot width", "slot depth", "slot length", "shaft length"),
        "draft-parallel-key": ("length", "width", "height"),
        "draft-hex-shaft": ("across flats", "length"),
        "draft-hollow-shaft": ("outer diameter", "bore diameter", "length"),
        "draft-flexure-hinge": ("overall length", "width", "thickness", "flexure length", "web thickness"),
        "draft-parallel-flexure": ("overall length", "overall width", "thickness", "beam thickness", "beam spacing"),
        "draft-cantilever-spring": ("overall length", "support width", "support height", "beam length", "beam width", "beam thickness"),
        "gear": ("module", "teeth", "pressure angle", "face width", "bore diameter"),
        "draft-rack": ("module", "teeth", "pressure angle", "face width", "overall length", "base height"),
        "draft-bearing-seat": ("bearing outer diameter", "shaft diameter", "seat depth", "base length", "base width", "base thickness"),
        "draft-pillow-block": ("base length", "base width", "base thickness", "housing length", "housing outer diameter", "bore diameter", "bearing center height"),
        "draft-bushing": ("outer diameter", "bore diameter", "length"),
        "draft-shaft-collar": ("outer diameter", "bore diameter", "width"),
        "draft-teardrop-hole": ("hole diameter", "plate width", "plate height", "plate thickness"),
        "draft-captive-nut-pocket": ("plate width", "plate height", "plate thickness", "across flats", "pocket depth", "clearance diameter"),
        "draft-lightening-hole": ("hole diameter", "center spacing", "plate width", "plate height", "plate thickness"),
        "draft-flanged-hole": ("hole diameter", "flange diameter", "flange height", "plate width", "plate height", "plate thickness"),
        "draft-drill-point": ("hole diameter", "bore depth", "included angle", "plate width", "plate height", "plate thickness"),
        "draft-heat-set-insert-boss": ("outer diameter", "pilot diameter", "boss height", "bore depth", "plate width", "plate height", "plate thickness"),
        "draft-o-ring-groove": ("shaft diameter", "groove width", "groove depth", "shaft length"),
        "draft-retaining-ring-groove": ("shaft diameter", "groove width", "groove depth", "shaft length"),
        "snub-cube": ("edge",),
        "draft-slot": ("overall length", "width", "plate width", "plate height", "plate thickness"),
        "draft-through-slot": ("overall length", "width", "plate width", "plate height", "plate thickness"),
        "draft-blind-slot": ("overall length", "width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-standoff": ("outer diameter", "hole diameter", "height", "plate width", "plate height", "plate thickness"),
        "draft-screw-boss": ("outer diameter", "hole diameter", "height", "plate width", "plate height", "plate thickness"),
        "draft-pin": ("diameter", "height", "plate width", "plate height", "plate thickness"),
        "draft-post": ("diameter", "height", "plate width", "plate height", "plate thickness"),
        "draft-pad": ("pad length", "pad width", "height", "plate width", "plate height", "plate thickness"),
        "draft-tab": ("pad length", "pad width", "height", "plate width", "plate height", "plate thickness"),
        "draft-open-pocket": ("pocket length", "pocket width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-stepped-pocket": ("upper length", "upper width", "upper depth", "lower length", "lower width", "additional depth", "plate width", "plate height", "plate thickness"),
        "draft-face-groove": ("outer diameter", "inner diameter", "depth", "plate width", "plate height", "plate thickness"),
        "draft-v-groove": ("groove length", "groove width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-square-groove": ("groove length", "groove width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-dovetail-groove": ("groove length", "top width", "bottom width", "depth", "plate width", "plate height", "plate thickness"),
        "draft-clipped-corner": ("clip width", "plate width", "plate height", "plate thickness"),
        "draft-notched-corner": ("notch length", "notch width", "plate width", "plate height", "plate thickness"),
        "draft-beveled-corner-3d": ("clip size", "plate width", "plate height", "plate thickness"),
        "draft-chamfered-vertex": ("clip size", "plate width", "plate height", "plate thickness"),
    }.get(variant)
    if primitive_dimensions:
        for key in primitive_dimensions:
            if key not in p or not math.isfinite(p[key]) or p[key] <= 0:
                raise ValueError(f"{entry['id']}: {key} must be a finite positive dimension")
    if variant == "draft-tube" and p["inner diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: inner diameter must be less than outer diameter")
    if variant == "draft-truncated-pyramid" and p["top width"] >= p["base width"]:
        raise ValueError(f"{entry['id']}: top width must be less than base width")
    if variant == "draft-rounded-box" and 2 * p["radius"] >= min(p["length"], p["width"], p["height"]):
        raise ValueError(f"{entry['id']}: radius must be less than half of every box dimension")
    if variant == "draft-chamfered-box" and 2 * p["chamfer"] >= min(p["length"], p["width"], p["height"]):
        raise ValueError(f"{entry['id']}: chamfer must be less than half of every box dimension")
    if variant == "draft-spherical-cap" and p["cap height"] > 2 * p["sphere radius"]:
        raise ValueError(f"{entry['id']}: cap height must not exceed the sphere diameter")
    if variant == "draft-spherical-sector" and p["sector angle"] >= 90:
        raise ValueError(f"{entry['id']}: sector angle must be less than 90 degrees for this solid")
    if variant == "draft-spherical-zone":
        lower = p["zone center offset"] - p["zone height"] / 2
        upper = p["zone center offset"] + p["zone height"] / 2
        if lower < -p["sphere radius"] or upper > p["sphere radius"]:
            raise ValueError(f"{entry['id']}: zone limits must remain inside the sphere")
    if variant == "draft-prolate-spheroid" and p["polar diameter"] <= p["equatorial diameter"]:
        raise ValueError(f"{entry['id']}: polar diameter must exceed equatorial diameter")
    if variant == "draft-oblate-spheroid" and p["polar diameter"] >= p["equatorial diameter"]:
        raise ValueError(f"{entry['id']}: polar diameter must be less than equatorial diameter")
    if variant == "draft-spherical-shell" and 2 * p["wall thickness"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: wall thickness must be less than the outer radius")
    if variant == "draft-stadium-solid" and p["overall length"] < p["width"]:
        raise ValueError(f"{entry['id']}: overall length must be at least the stadium width")
    if variant == "draft-rounded-cylinder" and 2 * p["edge radius"] >= min(p["diameter"], p["length"]):
        raise ValueError(f"{entry['id']}: edge radius must be less than half the diameter and length")
    if variant == "draft-partial-torus" and p["sweep angle"] >= 360:
        raise ValueError(f"{entry['id']}: sweep angle must be less than 360 degrees")
    if variant == "draft-lens" and p["center spacing"] >= p["sphere diameter"]:
        raise ValueError(f"{entry['id']}: center spacing must be less than the sphere diameter")
    if variant == "draft-obelisk" and p["shaft width"] >= p["base width"]:
        raise ValueError(f"{entry['id']}: shaft width must be less than base width")
    if variant == "draft-barrel" and p["maximum diameter"] <= p["end diameter"]:
        raise ValueError(f"{entry['id']}: maximum diameter must exceed end diameter")
    if variant == "draft-helical-coil" and (p["coil diameter"] <= p["wire diameter"] or p["pitch"] <= p["wire diameter"]):
        raise ValueError(f"{entry['id']}: coil diameter and pitch must both exceed the wire diameter")
    if variant == "draft-bore" and p["diameter"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: bore diameter must fit inside the plate")
    if variant == "draft-stepped-hole" and (p["lower diameter"] >= p["upper diameter"] or p["upper diameter"] >= min(p["plate width"], p["plate height"]) or p["upper depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: hole diameters and depth must fit the plate, with the lower diameter smaller")
    if variant == "draft-tapered-hole" and (p["top diameter"] == p["bottom diameter"] or max(p["top diameter"], p["bottom diameter"]) >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: taper diameters must differ and fit inside the plate")
    if variant in {"draft-clearance-hole", "draft-reamed-hole"} and p["diameter"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: hole diameter must fit inside the plate")
    if variant == "draft-pilot-hole" and (p["diameter"] >= min(p["plate width"], p["plate height"]) or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: pilot hole diameter and depth must fit inside the plate")
    if variant in {"draft-open-ended-slot", "draft-rectangular-cutout", "draft-rounded-rectangular-cutout"}:
        cut_length = p.get("overall length", p.get("length", 0))
        if cut_length >= p["plate width"] or p["width"] >= p["plate height"]:
            raise ValueError(f"{entry['id']}: cutout dimensions must fit inside the plate")
        if variant == "draft-rounded-rectangular-cutout" and 2 * p["radius"] >= min(p["length"], p["width"]):
            raise ValueError(f"{entry['id']}: cutout corner radius must be less than half its width and length")
    if variant in {"draft-u-notch", "draft-v-notch"} and (p["notch width"] >= p["plate width"] or p["notch depth"] >= p["plate height"]):
        raise ValueError(f"{entry['id']}: notch dimensions must fit inside the plate")
    if variant == "draft-keyhole-slot" and (p["slot width"] >= p["hole diameter"] or p["slot length"] <= p["hole diameter"] / 2 or p["slot length"] >= p["plate height"] or p["hole diameter"] >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: keyhole bore and connector dimensions must fit inside the plate and overlap")
    if variant == "draft-magnet-pocket" and (p["diameter"] >= min(p["plate width"], p["plate height"]) or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: round recess dimensions must fit inside the plate and remain blind")
    if variant == "draft-counter-recess" and (p["inner diameter"] >= p["outer diameter"] or p["outer diameter"] >= min(p["plate width"], p["plate height"]) or p["outer depth"] + p["additional depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: stepped recess dimensions must nest and remain blind")
    if variant == "draft-trench" and (p["length"] >= p["plate width"] or p["width"] >= p["plate height"] or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: trench dimensions must fit inside the plate and remain blind")
    if variant == "draft-collar" and p["inner diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: collar bore must be smaller than its outside diameter")
    if variant == "draft-shoulder" and p["upper diameter"] >= p["base diameter"]:
        raise ValueError(f"{entry['id']}: shoulder upper diameter must be smaller than its base diameter")
    if variant in {"draft-dome", "draft-bump"} and 2 * p["radius"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: dome must fit inside the plate footprint")
    if variant == "draft-rim" and (p["inner diameter"] >= p["outer diameter"] or p["outer diameter"] >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: rim diameters must nest and fit the plate")
    if variant == "draft-web" and (p["length"] >= p["plate width"] or p["thickness"] >= p["plate height"]):
        raise ValueError(f"{entry['id']}: web footprint must fit inside the plate")
    if variant == "draft-step" and (p["width"] >= p["plate width"] or p["depth"] >= p["plate height"]):
        raise ValueError(f"{entry['id']}: raised step footprint must fit inside the plate")
    if variant == "draft-plinth" and (p["upper width"] >= p["base width"] or p["upper depth"] >= p["base depth"]):
        raise ValueError(f"{entry['id']}: plinth top must be smaller than its base")
    if variant == "draft-hex-head-bolt" and p["head across flats"] <= p["nominal diameter"]:
        raise ValueError(f"{entry['id']}: bolt head must be wider than its shank")
    if variant == "draft-hex-nut" and p["bore diameter"] >= p["across flats"]:
        raise ValueError(f"{entry['id']}: nut bore must fit inside the hex body")
    if variant == "draft-flat-washer" and p["inner diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: washer bore must be smaller than its outside diameter")
    if variant == "draft-socket-head-cap-screw" and (p["head diameter"] <= p["nominal diameter"] or p["socket across flats"] >= p["head diameter"] or p["socket depth"] >= p["head height"]):
        raise ValueError(f"{entry['id']}: head and socket dimensions must fit around the screw shank")
    if variant in {"draft-button-head-screw", "draft-flat-head-screw"} and p["head diameter"] <= p["nominal diameter"]:
        raise ValueError(f"{entry['id']}: screw head must be wider than its shank")
    if variant == "draft-square-nut" and p["bore diameter"] >= p["across flats"]:
        raise ValueError(f"{entry['id']}: nut bore must fit inside the square body")
    if variant == "draft-fender-washer" and p["inner diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: washer bore must be smaller than its outside diameter")
    if variant == "draft-flange-nut" and (p["bore diameter"] >= p["across flats"] or p["flange diameter"] <= p["across flats"]):
        raise ValueError(f"{entry['id']}: flange and nut bore must fit the hex body")
    if variant == "draft-stepped-shaft" and p["small diameter"] >= p["large diameter"]:
        raise ValueError(f"{entry['id']}: small shaft diameter must be less than the large diameter")
    if variant in {"draft-d-flat", "draft-double-d-shaft"} and 0 < p["flat depth"] >= p["diameter"] / 2:
        raise ValueError(f"{entry['id']}: each shaft flat must remain within the shaft radius")
    if variant == "draft-keyseat" and (p["slot width"] >= p["shaft diameter"] or p["slot depth"] >= p["shaft diameter"] / 2 or p["slot length"] >= p["shaft length"]):
        raise ValueError(f"{entry['id']}: keyseat dimensions must fit on the shaft")
    if variant == "draft-hollow-shaft" and p["bore diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: shaft bore must be smaller than its outside diameter")
    if variant == "draft-flexure-hinge" and (p["flexure length"] >= p["overall length"] or p["web thickness"] >= p["thickness"]):
        raise ValueError(f"{entry['id']}: hinge web must fit between its rigid ends and within the stock thickness")
    if variant == "draft-parallel-flexure" and (p["beam spacing"] + p["beam thickness"] > p["overall width"] or p["beam length"] >= p["overall length"]):
        raise ValueError(f"{entry['id']}: parallel beams must fit the frame dimensions")
    if variant == "draft-cantilever-spring" and p["beam length"] >= p["overall length"]:
        raise ValueError(f"{entry['id']}: cantilever beam must be shorter than its overall fixture")
    if variant == "gear" and (not p["teeth"].is_integer() or p["teeth"] < 8 or not 14 <= p["pressure angle"] <= 35):
        raise ValueError(f"{entry['id']}: involute gear needs an integer tooth count of at least 8 and a pressure angle from 14 to 35 degrees")
    if variant == "gear" and (p["bore diameter"] >= p["module"] * (p["teeth"] - 2.5) or p["face width"] <= 0):
        raise ValueError(f"{entry['id']}: gear bore and face width must fit the tooth-root envelope")
    if variant == "draft-rack" and (not p["teeth"].is_integer() or p["teeth"] < 2 or not 14 <= p["pressure angle"] <= 35):
        raise ValueError(f"{entry['id']}: rack needs an integer tooth count of at least 2 and a pressure angle from 14 to 35 degrees")
    if variant == "draft-rack" and (p["overall length"] <= math.pi * p["module"] * p["teeth"] or p["face width"] <= 0 or p["base height"] <= 0):
        raise ValueError(f"{entry['id']}: rack length must exceed its pitch length and all other dimensions must be positive")
    if variant == "draft-bearing-seat" and (p["shaft diameter"] >= p["bearing outer diameter"] or p["bearing outer diameter"] >= min(p["base length"], p["base width"]) or p["seat depth"] >= p["base thickness"]):
        raise ValueError(f"{entry['id']}: bearing seat and bore must fit within the base and seat depth must be blind")
    if variant == "draft-pillow-block" and (p["bore diameter"] >= p["housing outer diameter"] or p["housing outer diameter"] > p["base width"] or p["housing length"] >= p["base length"] or p["bearing center height"] <= p["base thickness"]):
        raise ValueError(f"{entry['id']}: pillow-block housing and bore must fit the base geometry")
    if variant in {"draft-bushing", "draft-shaft-collar"} and p["bore diameter"] >= p["outer diameter"]:
        raise ValueError(f"{entry['id']}: annular sleeve bore must be smaller than its outer diameter")
    if variant == "draft-teardrop-hole" and p["hole diameter"] >= min(p["plate width"], p["plate height"] / math.sqrt(2)):
        raise ValueError(f"{entry['id']}: teardrop profile must fit inside the plate")
    if variant == "draft-captive-nut-pocket" and (p["pocket depth"] >= p["plate thickness"] or p["clearance diameter"] >= p["across flats"] or 2 * p["across flats"] / math.sqrt(3) >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: nut pocket, bore, and depth must fit inside the plate")
    if variant == "draft-lightening-hole" and (p["hole diameter"] >= p["plate height"] or p["center spacing"] <= p["hole diameter"] or p["center spacing"] + p["hole diameter"] >= p["plate width"]):
        raise ValueError(f"{entry['id']}: paired holes must fit inside the plate")
    if variant == "draft-flanged-hole" and (p["hole diameter"] >= p["flange diameter"] or p["flange diameter"] >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: flange and through-hole must fit within the plate")
    if variant == "draft-drill-point" and (p["hole diameter"] >= min(p["plate width"], p["plate height"]) or p["included angle"] >= 180 or p["bore depth"] + (p["hole diameter"] / 2) / math.tan(math.radians(p["included angle"] / 2)) >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: drill point must fit inside the plate with an included angle below 180 degrees")
    if variant == "draft-heat-set-insert-boss" and (p["pilot diameter"] >= p["outer diameter"] or p["outer diameter"] >= min(p["plate width"], p["plate height"]) or p["boss height"] + p["plate thickness"] < p["bore depth"]):
        raise ValueError(f"{entry['id']}: insert boss, bore, and depth must fit inside the fixture")
    if variant in {"draft-o-ring-groove", "draft-retaining-ring-groove"} and (2 * p["groove depth"] >= p["shaft diameter"] or p["groove width"] >= p["shaft length"]):
        raise ValueError(f"{entry['id']}: annular shaft groove must remain inside the shaft dimensions")
    if variant in {"draft-slot", "draft-through-slot", "draft-blind-slot"}:
        if p["overall length"] < p["width"] or p["overall length"] >= p["plate width"] or p["width"] >= p["plate height"]:
            raise ValueError(f"{entry['id']}: slot dimensions must fit inside the plate and overall length must be at least its width")
        if variant == "draft-blind-slot" and p["depth"] >= p["plate thickness"]:
            raise ValueError(f"{entry['id']}: blind slot depth must be less than plate thickness")
    if variant in {"draft-standoff", "draft-screw-boss"} and (p["hole diameter"] >= p["outer diameter"] or p["outer diameter"] >= min(p["plate width"], p["plate height"])):
        raise ValueError(f"{entry['id']}: boss hole must fit within its outside diameter and plate")
    if variant in {"draft-pin", "draft-post"} and p["diameter"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: cylinder diameter must fit on the plate")
    if variant in {"draft-pad", "draft-tab"} and (p["pad length"] >= p["plate width"] or p["pad width"] >= p["plate height"]):
        raise ValueError(f"{entry['id']}: raised footprint must fit inside the plate")
    if variant == "draft-open-pocket" and (p["pocket length"] >= p["plate width"] or p["pocket width"] >= p["plate height"] or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: open pocket must fit within the plate and remain shallower than its thickness")
    if variant == "draft-stepped-pocket" and (p["lower length"] >= p["upper length"] or p["lower width"] >= p["upper width"] or p["upper length"] >= p["plate width"] or p["upper width"] >= p["plate height"] or p["upper depth"] + p["additional depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: stepped pocket dimensions must nest and fit the plate")
    if variant == "draft-face-groove" and (p["inner diameter"] >= p["outer diameter"] or p["outer diameter"] >= min(p["plate width"], p["plate height"]) or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: face groove diameters and depth must fit the plate")
    if variant in {"draft-v-groove", "draft-square-groove"} and (p["groove length"] >= p["plate width"] or p["groove width"] >= p["plate height"] or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: groove dimensions must fit inside the plate and remain shallower than its thickness")
    if variant in {"draft-dovetail-groove", "draft-dovetail-slot"} and (p["groove length"] >= p["plate width"] or p["bottom width"] <= p["top width"] or p["bottom width"] >= p["plate height"] or p["depth"] >= p["plate thickness"]):
        raise ValueError(f"{entry['id']}: dovetail bottom must be wider than its top and fit inside the plate")
    if variant == "draft-clipped-corner" and p["clip width"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: clipped corner width must fit inside the plate")
    if variant == "draft-notched-corner" and (p["notch length"] >= p["plate width"] or p["notch width"] >= p["plate height"]):
        raise ValueError(f"{entry['id']}: corner notch must fit inside the plate")
    if variant in {"draft-beveled-corner-3d", "draft-chamfered-vertex"} and p["clip size"] >= min(p["plate width"], p["plate height"], p["plate thickness"]):
        raise ValueError(f"{entry['id']}: vertex clip size must fit inside every plate dimension")
    if variant in {"draft-eased-edge", "draft-half-bullnose", "draft-cove"} and 2 * p["radius"] >= min(p["width"], p["height"]):
        raise ValueError(f"{entry['id']}: edge radius must be less than half the coupon width and height")
    if variant == "draft-lipped-edge" and (p["lip thickness"] >= p["width"] or p["lip height"] >= p["width"]):
        raise ValueError(f"{entry['id']}: lip dimensions must fit the edge coupon")
    if variant == "draft-waterfall-edge" and p["edge thickness"] >= p["top depth"]:
        raise ValueError(f"{entry['id']}: waterfall return thickness must be less than the top depth")
    if variant == "draft-mitered-edge" and 2 * p["chamfer width"] >= min(p["width"], p["height"]):
        raise ValueError(f"{entry['id']}: miter width must be less than half the coupon width and height")
    if variant == "draft-stepped-edge" and (2 * p["step width"] >= p["width"] or p["first step depth"] + p["second step depth"] >= p["height"]):
        raise ValueError(f"{entry['id']}: stepped edge cuts must fit within the coupon")
    if variant == "draft-drip-edge" and 2 * p["groove radius"] >= min(p["width"], p["height"]):
        raise ValueError(f"{entry['id']}: drip groove radius must be less than half the coupon width and height")
    if variant == "draft-outside-corner-radius" and 2 * p["radius"] >= min(p["plate width"], p["plate height"]):
        raise ValueError(f"{entry['id']}: corner radius must be less than half the plate width and height")
    if variant in {"draft-inside-corner-radius", "draft-radiused-notch", "draft-reverse-corner-radius"} and not 0 < p["radius"] < 5:
        raise ValueError(f"{entry['id']}: corner radius must be positive and less than the 5 mm fixture limit")
    if variant == "draft-dog-bone-relief" and (p["notch length"] >= p["plate width"] or p["notch width"] >= p["plate height"] or p["relief radius"] >= min(p["notch length"], p["notch width"])):
        raise ValueError(f"{entry['id']}: dog-bone notch and relief must fit inside the plate")
    if variant == "draft-cylinder-with-domed-end" and not math.isclose(p["dome height"], p["diameter"] / 2, rel_tol=0, abs_tol=1e-8):
        raise ValueError(f"{entry['id']}: this example uses a hemispherical dome, so dome height must equal the radius")
    if variant == "draft-stepped-cylinder" and p["upper diameter"] >= p["base diameter"]:
        raise ValueError(f"{entry['id']}: upper diameter must be less than base diameter")
    if variant == "draft-cube":
        edge = p["edge"]
        return Box(edge, edge, edge), p
    if variant == "gear":
        module, teeth = p["module"], int(p["teeth"])
        pitch_radius = module * teeth / 2
        base_radius = pitch_radius * math.cos(math.radians(p["pressure angle"]))
        root_radius = module * (teeth - 2.5) / 2
        outside_radius = module * (teeth + 2) / 2
        pitch_half = math.pi / (2 * teeth)
        pressure = math.radians(p["pressure angle"])
        involute_pressure = math.tan(pressure) - pressure

        def involute_at(radius: float) -> float:
            if radius <= base_radius:
                return 0.0
            angle = math.acos(base_radius / radius)
            return math.tan(angle) - angle

        base_half = pitch_half + involute_pressure
        root_half = base_half + 0.02
        tooth_pitch = 2 * math.pi / teeth
        radii = [base_radius + (outside_radius - base_radius) * index / 12 for index in range(13)]
        points = []
        for tooth in range(teeth):
            center_angle = tooth * tooth_pitch
            left_flank = [(root_radius, center_angle - root_half)]
            for radius in radii:
                half_width = pitch_half + involute_pressure - involute_at(radius)
                left_flank.append((radius, center_angle - half_width))
            points.extend((r * math.cos(a), r * math.sin(a)) for r, a in left_flank)
            outside_half = pitch_half + involute_pressure - involute_at(outside_radius)
            points.extend(
                (outside_radius * math.cos(center_angle - outside_half + 2 * outside_half * step / 4),
                 outside_radius * math.sin(center_angle - outside_half + 2 * outside_half * step / 4))
                for step in range(1, 5)
            )
            right_flank = []
            for radius in reversed(radii[:-1]):
                half_width = pitch_half + involute_pressure - involute_at(radius)
                right_flank.append((radius, center_angle + half_width))
            right_flank.append((root_radius, center_angle + root_half))
            points.extend((r * math.cos(a), r * math.sin(a)) for r, a in right_flank)
            gap_start, gap_end = center_angle + root_half, center_angle + tooth_pitch - root_half
            points.extend(
                (root_radius * math.cos(gap_start + (gap_end - gap_start) * step / 4),
                 root_radius * math.sin(gap_start + (gap_end - gap_start) * step / 4))
                for step in range(1, 4)
            )
        outline = Polygon(*points)
        profile = outline - Circle(p["bore diameter"] / 2)
        solid = extrude(profile, amount=p["face width"])
        derived = {
            "pitch diameter": module * teeth,
            "base diameter": 2 * base_radius,
            "root diameter": 2 * root_radius,
            "outside diameter": 2 * outside_radius,
            "tooth profile points": len(points),
        }
        return solid, {**p, **derived}
    if variant == "draft-rack":
        module, teeth, pressure = p["module"], int(p["teeth"]), math.radians(p["pressure angle"])
        circular_pitch = math.pi * module
        pitch_length = circular_pitch * teeth
        addendum, dedendum = module, 1.25 * module
        tooth_depth = addendum + dedendum
        root_width = math.pi * module / 2 + 2 * dedendum * math.tan(pressure)
        tip_width = root_width - 2 * tooth_depth * math.tan(pressure)
        if tip_width <= 0:
            raise ValueError(f"{entry['id']}: pressure angle and module leave no usable tooth tip")
        points = [(-p["overall length"] / 2, 0), (p["overall length"] / 2, 0),
                  (p["overall length"] / 2, p["base height"])]
        for tooth in reversed(range(teeth)):
            center = -pitch_length / 2 + circular_pitch * (tooth + 0.5)
            points.extend([
                (center + root_width / 2, p["base height"]),
                (center + tip_width / 2, p["base height"] + tooth_depth),
                (center - tip_width / 2, p["base height"] + tooth_depth),
                (center - root_width / 2, p["base height"]),
            ])
        points.append((-p["overall length"] / 2, p["base height"]))
        solid = extrude(Polygon(*points), amount=p["face width"])
        derived = {
            "circular pitch": circular_pitch,
            "pitch length": pitch_length,
            "addendum": addendum,
            "dedendum": dedendum,
            "tooth root width": root_width,
            "tooth tip width": tip_width,
            "overall height": p["base height"] + tooth_depth,
        }
        return solid, {**p, **derived}
    if variant == "draft-bearing-seat":
        length, width, thickness = p["base length"], p["base width"], p["base thickness"]
        stock = Box(length, width, thickness)
        bore = Pos(0, 0, 0) * Cylinder(p["shaft diameter"] / 2, thickness + 2)
        seat = Pos(0, 0, thickness / 2 - p["seat depth"] / 2) * Cylinder(p["bearing outer diameter"] / 2, p["seat depth"])
        return stock - bore - seat, p
    if variant == "draft-pillow-block":
        base = Pos(0, 0, p["base thickness"] / 2) * Box(p["base length"], p["base width"], p["base thickness"])
        outer = Pos(0, 0, p["bearing center height"]) * Rot(0, 90, 0) * Cylinder(p["housing outer diameter"] / 2, p["housing length"])
        bore = Pos(0, 0, p["bearing center height"]) * Rot(0, 90, 0) * Cylinder(p["bore diameter"] / 2, p["housing length"] + 2)
        return base + outer - bore, p
    if variant in {"draft-bushing", "draft-shaft-collar"}:
        outer, bore = p["outer diameter"], p["bore diameter"]
        length = p["length"] if variant == "draft-bushing" else p["width"]
        sleeve = Cylinder(outer / 2, length)
        return sleeve - Cylinder(bore / 2, length + 2), p
    if variant == "draft-teardrop-hole":
        radius = p["hole diameter"] / 2
        side = radius / math.sqrt(2)
        profile = Circle(radius) + Polygon((-side, side), (side, side), (0, radius * math.sqrt(2)))
        cutter = extrude(profile, amount=p["plate thickness"] + 2)
        plate = Box(p["plate width"], p["plate height"], p["plate thickness"])
        return plate - Pos(0, 0, -p["plate thickness"] / 2 - 1) * cutter, p
    if variant == "draft-captive-nut-pocket":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        hole = Cylinder(p["clearance diameter"] / 2, thickness + 2)
        pocket = Pos(0, 0, thickness / 2 - p["pocket depth"]) * extrude(
            RegularPolygon(p["across flats"] / math.sqrt(3), 6), amount=p["pocket depth"]
        )
        return plate - hole - pocket, p
    if variant == "draft-lightening-hole":
        plate = Box(p["plate width"], p["plate height"], p["plate thickness"])
        holes = [Pos(x, 0, 0) * Cylinder(p["hole diameter"] / 2, p["plate thickness"] + 2)
                 for x in (-p["center spacing"] / 2, p["center spacing"] / 2)]
        return plate - holes[0] - holes[1], p
    if variant == "draft-flanged-hole":
        thickness, flange_height = p["plate thickness"], p["flange height"]
        plate = Box(p["plate width"], p["plate height"], thickness)
        flange = Pos(0, 0, thickness / 2 + flange_height / 2) * Cylinder(p["flange diameter"] / 2, flange_height)
        bore = Pos(0, 0, flange_height / 2) * Cylinder(p["hole diameter"] / 2, thickness + flange_height + 2)
        return plate + flange - bore, p
    if variant == "draft-drill-point":
        thickness, depth = p["plate thickness"], p["bore depth"]
        radius = p["hole diameter"] / 2
        point_depth = radius / math.tan(math.radians(p["included angle"] / 2))
        top = thickness / 2
        bore = Pos(0, 0, top - depth / 2) * Cylinder(radius, depth)
        point = Pos(0, 0, top - depth - point_depth / 2) * Cone(0, radius, point_depth)
        plate = Box(p["plate width"], p["plate height"], thickness)
        return plate - bore - point, {**p, "drill point depth": point_depth}
    if variant == "draft-heat-set-insert-boss":
        thickness, height = p["plate thickness"], p["boss height"]
        plate = Box(p["plate width"], p["plate height"], thickness)
        boss = Pos(0, 0, thickness / 2 + height / 2) * Cylinder(p["outer diameter"] / 2, height)
        bore = Pos(0, 0, thickness / 2 + height - p["bore depth"] / 2) * Cylinder(p["pilot diameter"] / 2, p["bore depth"])
        return plate + boss - bore, p
    if variant in {"draft-o-ring-groove", "draft-retaining-ring-groove"}:
        radius, depth = p["shaft diameter"] / 2, p["groove depth"]
        shaft = Cylinder(radius, p["shaft length"])
        groove_outer = Cylinder(radius + 1, p["groove width"])
        groove_core = Cylinder(radius - depth, p["groove width"] + 2)
        groove = groove_outer - groove_core
        return shaft - groove, p
    if variant == "draft-flexure-hinge":
        end_length = (p["overall length"] - p["flexure length"]) / 2
        half = p["overall length"] / 2
        left = Pos(-half + end_length / 2, 0, p["thickness"] / 2) * Box(end_length, p["width"], p["thickness"])
        right = Pos(half - end_length / 2, 0, p["thickness"] / 2) * Box(end_length, p["width"], p["thickness"])
        web = Pos(0, 0, p["thickness"] / 2) * Box(p["flexure length"], p["width"], p["web thickness"])
        return left + web + right, p
    if variant == "draft-parallel-flexure":
        end_length = (p["overall length"] - p["beam length"]) / 2
        half = p["overall length"] / 2
        left = Pos(-half + end_length / 2, 0, 0) * Box(end_length, p["overall width"], p["thickness"])
        right = Pos(half - end_length / 2, 0, 0) * Box(end_length, p["overall width"], p["thickness"])
        beams = [Pos(0, y, 0) * Box(p["beam length"], p["beam thickness"], p["thickness"])
                 for y in (-p["beam spacing"] / 2, p["beam spacing"] / 2)]
        return left + right + beams[0] + beams[1], p
    if variant == "draft-cantilever-spring":
        support_length = p["overall length"] - p["beam length"]
        support = Pos(-p["overall length"] / 2 + support_length / 2, 0, p["support height"] / 2) * Box(support_length, p["support width"], p["support height"])
        beam = Pos(-p["overall length"] / 2 + support_length + p["beam length"] / 2, 0, p["support height"] / 2) * Box(p["beam length"], p["beam width"], p["beam thickness"])
        return support + beam, p
    if variant == "draft-stepped-shaft":
        large_length, small_length = p["large length"], p["small length"]
        if not math.isclose(large_length + small_length, p["overall length"], rel_tol=0, abs_tol=1e-8):
            raise ValueError(f"{entry['id']}: segment lengths must sum to the overall length")
        large_z = -p["overall length"] / 2
        small_z = large_z + large_length
        large = Pos(0, 0, large_z) * Cylinder(p["large diameter"] / 2, large_length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        small = Pos(0, 0, small_z) * Cylinder(p["small diameter"] / 2, small_length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return large + small, p
    if variant in {"draft-d-flat", "draft-double-d-shaft"}:
        radius, flat_depth, length = p["diameter"] / 2, p["flat depth"], p["length"]
        shaft = Cylinder(radius, length)
        cut_height = 2 * radius
        flat_y = radius - flat_depth
        cutter = Pos(0, -flat_y - cut_height / 2, 0) * Box(2 * radius + 2, cut_height, length + 2)
        shaft = shaft - cutter
        if variant == "draft-double-d-shaft":
            shaft = shaft - (Rot(180, 0, 0) * cutter)
        return shaft, p
    if variant == "draft-keyseat":
        radius, length = p["shaft diameter"] / 2, p["shaft length"]
        shaft = Cylinder(radius, length)
        slot_width, slot_depth, slot_length = p["slot width"], p["slot depth"], p["slot length"]
        cutter_height = slot_depth + 1
        cutter = Pos(0, radius - slot_depth + cutter_height / 2, 0) * Box(slot_width, cutter_height, slot_length)
        return shaft - cutter, p
    if variant == "draft-parallel-key":
        return Box(p["width"], p["height"], p["length"]), p
    if variant == "draft-hex-shaft":
        radius = p["across flats"] / math.sqrt(3)
        return extrude(RegularPolygon(radius, 6), p["length"]), p
    if variant == "draft-hollow-shaft":
        outer = Cylinder(p["outer diameter"] / 2, p["length"])
        bore = Cylinder(p["bore diameter"] / 2, p["length"] + 2)
        return outer - bore, p
    if variant == "draft-cuboid":
        return Box(p["width"], p["depth"], p["height"]), p
    if variant == "draft-cylinder":
        return Cylinder(p["diameter"] / 2, p["height"]), p
    if variant == "draft-tube":
        outer = Cylinder(p["outer diameter"] / 2, p["length"])
        inner = Cylinder(p["inner diameter"] / 2, p["length"] + 2)
        return outer - inner, p
    if variant == "draft-cone":
        return Cone(p["base diameter"] / 2, 0, p["height"]), p
    if variant == "draft-sphere":
        return Sphere(p["diameter"] / 2), p
    if variant == "draft-hemisphere":
        radius = p["diameter"] / 2
        upper_half = Pos(0, 0, radius / 2) * Box(p["diameter"], p["diameter"], radius)
        return Sphere(radius) & upper_half, p
    if variant == "draft-truncated-pyramid":
        base, top, height = p["base width"], p["top width"], p["height"]
        return loft([Rectangle(base, base), Pos(0, 0, height) * Rectangle(top, top)]), p
    if variant == "draft-hexagonal-prism":
        return extrude(RegularPolygon(p["across corners"] / 2, 6), p["length"]), p
    if variant == "draft-rounded-box":
        return fillet(Box(p["length"], p["width"], p["height"]).edges(), p["radius"]), p
    if variant == "draft-chamfered-box":
        return chamfer(Box(p["length"], p["width"], p["height"]).edges(), p["chamfer"]), p
    if variant == "draft-square-pyramid":
        half = p["base width"] / 2
        vertices = [(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0), (0, 0, p["height"])]
        return ConvexPolyhedron(vertices), p
    if variant == "draft-wedge":
        length, width, height = p["length"], p["width"], p["height"]
        vertices = [(0, 0, 0), (length, 0, 0), (length, width, 0), (0, width, 0), (length, 0, height), (length, width, height)]
        return ConvexPolyhedron(vertices), p
    if variant == "draft-stepped-cylinder":
        base = Cylinder(p["base diameter"] / 2, p["base height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        upper = Pos(0, 0, p["base height"]) * Cylinder(p["upper diameter"] / 2, p["upper height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + upper, p
    if variant == "draft-triangular-pyramid":
        leg, height = p["base leg"], p["height"]
        vertices = [(0, 0, 0), (leg, 0, 0), (0, leg, 0), (leg / 3, leg / 3, height)]
        return ConvexPolyhedron(vertices), p
    if variant == "draft-spherical-cap":
        radius, height = p["sphere radius"], p["cap height"]
        clip = Pos(0, 0, radius - height) * Box(2 * radius, 2 * radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return Sphere(radius) & clip, p
    if variant == "draft-spherical-sector":
        radius, angle = p["sphere radius"], p["sector angle"]
        arc = Plane.XZ * CenterArc((0, 0), radius, 90, -angle)
        profile = Face(Wire.combine([arc, Line(arc.end_point(), (0, 0)), Line((0, 0), arc.start_point())])[0])
        return revolve(profile, axis=Axis.Z), p
    if variant == "draft-bicone":
        radius, height = p["diameter"] / 2, p["cone height"]
        upper = Cone(radius, 0, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return upper + Rot(180, 0, 0) * upper, p
    if variant == "draft-cylinder-with-domed-end":
        radius, length = p["diameter"] / 2, p["straight length"]
        barrel = Cylinder(radius, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        sphere = Pos(0, 0, length) * Sphere(radius)
        hemisphere_clip = Pos(0, 0, length) * Box(2 * radius, 2 * radius, radius, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return barrel + (sphere & hemisphere_clip), p
    if variant == "draft-oblique-cylinder":
        radius = p["diameter"] / 2
        lower = Circle(radius)
        upper = Pos(p["axis offset"], 0, p["vertical rise"]) * Circle(radius)
        return loft([lower, upper]), {**p, "axis length": math.hypot(p["axis offset"], p["vertical rise"])}
    if variant == "draft-spherical-zone":
        radius, height, center = p["sphere radius"], p["zone height"], p["zone center offset"]
        slab = Pos(0, 0, center) * Box(2 * radius, 2 * radius, height)
        return Sphere(radius) & slab, {**p, "lower plane z": center - height / 2, "upper plane z": center + height / 2}
    if variant in {"draft-prolate-spheroid", "draft-oblate-spheroid"}:
        return spheroid(p["equatorial diameter"], p["polar diameter"]), p
    if variant == "draft-oblique-cone":
        apex = Pos(p["apex offset"], 0, p["height"]) * Vertex(0, 0, 0)
        return loft([Circle(p["base diameter"] / 2), apex]), p
    if variant == "draft-oblique-prism":
        x, y, rise, offset = p["base leg x"], p["base leg y"], p["vertical rise"], p["axis offset"]
        lower = [(0, 0, 0), (x, 0, 0), (0, y, 0)]
        upper = [(px + offset, py, pz + rise) for px, py, pz in lower]
        return ConvexPolyhedron(lower + upper), p
    if variant == "draft-spherical-shell":
        outer_radius = p["outer diameter"] / 2
        inner_radius = outer_radius - p["wall thickness"]
        return Sphere(outer_radius) - Sphere(inner_radius), p
    if variant == "draft-stadium-solid":
        length, width = p["overall length"], p["width"]
        radius = width / 2
        end_offset = (length - width) / 2
        profile = Rectangle(length - width, width) + Pos(-end_offset, 0) * Circle(radius) + Pos(end_offset, 0) * Circle(radius)
        return extrude(profile, amount=p["depth"]), p
    if variant == "draft-rounded-cylinder":
        cylinder = Cylinder(p["diameter"] / 2, p["length"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        return fillet(cylinder.edges().filter_by(GeomType.CIRCLE), p["edge radius"]), p
    if variant == "draft-partial-torus":
        return Torus(p["major radius"], p["tube radius"], major_angle=p["sweep angle"]), p
    if variant == "draft-obelisk":
        base_width, shaft_width = p["base width"], p["shaft width"]
        shaft_height, pyramid_height = p["shaft height"], p["pyramid height"]
        shaft = loft([Rectangle(base_width, base_width), Pos(0, 0, shaft_height) * Rectangle(shaft_width, shaft_width)])
        half = shaft_width / 2
        top = ConvexPolyhedron([
            (-half, -half, shaft_height), (half, -half, shaft_height),
            (half, half, shaft_height), (-half, half, shaft_height),
            (0, 0, shaft_height + pyramid_height),
        ])
        return shaft + top, p
    if variant == "draft-barrel":
        length = p["overall length"]
        end_radius, max_radius = p["end diameter"] / 2, p["maximum diameter"] / 2
        arc = Plane.XZ * EllipticalCenterArc(
            (end_radius, length / 2), max_radius - end_radius, length / 2,
            start_angle=-90, arc_size=180,
        )
        bottom = (0, 0, 0)
        top = (0, 0, length)
        profile = Face(Wire.combine([
            arc, Line(arc.end_point(), top), Line(top, bottom), Line(bottom, arc.start_point()),
        ])[0])
        return revolve(profile, axis=Axis.Z), p
    if variant == "draft-lens":
        radius, half_spacing = p["sphere diameter"] / 2, p["center spacing"] / 2
        left = Pos(-half_spacing, 0, 0) * Sphere(radius)
        right = Pos(half_spacing, 0, 0) * Sphere(radius)
        common = BRepAlgoAPI_Common(left.wrapped, right.wrapped)
        common.Build()
        solids = TopExp_Explorer(common.Shape(), TopAbs_SOLID)
        if not common.IsDone() or not solids.More():
            raise ValueError(f"{entry['id']}: sphere intersection did not produce a solid")
        return Solid.cast(TopoDS.Solid_s(solids.Current())), p
    if variant in {"tetrahedron", "octahedron", "dodecahedron", "icosahedron"}:
        solid = ConvexPolyhedron(platonic_vertices(variant, p["edge"]))
        # The unrotated tetrahedron has a face normal exactly parallel to
        # the isometric camera. Keep the fixed camera and reveal its depth.
        if variant == "tetrahedron":
            solid = solid.rotate(Axis.Z, 45)
        return solid, p
    if variant == "stellated-octahedron":
        tetrahedron = platonic_vertices("tetrahedron", p["edge"])
        first = ConvexPolyhedron(tetrahedron)
        opposing = ConvexPolyhedron([(-x, -y, -z) for x, y, z in tetrahedron])
        return first + opposing, p
    polyhedra = {
        "hexahedron", "truncated-tetrahedron", "cuboctahedron", "truncated-cube",
        "truncated-octahedron", "rhombicuboctahedron", "truncated-icosahedron",
        "icosidodecahedron", "rhombic-dodecahedron", "triakis-tetrahedron",
        "antiprism", "bipyramid", "trapezohedron", "geodesic-sphere",
        "geodesic-dome", "low-poly-faceted-solid", "snub-cube",
    }
    if variant in polyhedra:
        return ConvexPolyhedron(polyhedron_vertices(variant, p["edge"])), p
    if variant in {"helix", "spring", "draft-compression-spring", "draft-helical-coil"}:
        if variant == "helix":
            diameter, pitch, tube_radius = p["diameter"], p["pitch"], 0.5
            turns = 3
            centerline_radius = diameter / 2 - tube_radius
            height = pitch * turns
        elif variant in {"spring", "draft-compression-spring"}:
            outside_diameter, wire_diameter = p["outside diameter"], p["wire diameter"]
            tube_radius = wire_diameter / 2
            centerline_radius = outside_diameter / 2 - tube_radius
            turns = 6
            pitch = max(wire_diameter * 2.5, wire_diameter + 0.5)
            height = pitch * turns
            diameter = outside_diameter
        else:
            diameter, wire_diameter = p["coil diameter"], p["wire diameter"]
            tube_radius = wire_diameter / 2
            centerline_radius = diameter / 2 - tube_radius
            pitch, turns = p["pitch"], p["turns"]
            height = pitch * turns
        if centerline_radius <= tube_radius:
            raise ValueError(f"{entry['id']}: coil diameter must exceed the wire diameter")
        path = Helix(pitch=pitch, height=height, radius=centerline_radius)
        tangent = (0, 2 * math.pi * centerline_radius / pitch, 1)
        section_plane = Plane(origin=(centerline_radius, 0, 0), x_dir=(1, 0, 0), z_dir=tangent)
        shape = sweep(section_plane * Circle(tube_radius), path=path, is_frenet=True)
        return shape, {**p, "centerline radius": centerline_radius, "tube radius": tube_radius, "fixture turns": turns, "fixture pitch": pitch, "path height": height}
    if variant in {"through", "blind", "counterbore", "countersink", "spotface"}:
        # A clearly documented plate fixture makes the cut measurable while
        # keeping every vocabulary dimension directly tied to the YAML values.
        if variant == "through":
            diameter, thickness = p["diameter"], p["plate thickness"]
            plate = Box(max(40.0, diameter * 4), max(40.0, diameter * 4), thickness)
            return plate - Cylinder(diameter / 2, thickness + 2), p
        if variant == "blind":
            diameter, depth = p["diameter"], p["depth"]
            thickness = depth + 4
            plate = Box(max(40.0, diameter * 4), max(40.0, diameter * 4), thickness)
            cutter = Pos(0, 0, thickness / 2) * Cylinder(diameter / 2, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - cutter, p
        if variant == "counterbore":
            diameter, cb_dia, depth = p["hole diameter"], p["counterbore diameter"], p["depth"]
            width, length, thickness = p["plate width"], p["plate height"], p["plate thickness"]
            plate = Box(width, length, thickness)
            through = Cylinder(diameter / 2, thickness + 2)
            cb = Pos(0, 0, thickness / 2) * Cylinder(cb_dia / 2, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - through - cb, p
        if variant == "countersink":
            diameter, sink_dia, angle = p["hole diameter"], p["sink diameter"], p["included angle"]
            depth = (sink_dia - diameter) / (2 * math.tan(math.radians(angle / 2)))
            thickness = max(12.0, depth + 4)
            plate = Box(max(40.0, sink_dia * 4), max(40.0, sink_dia * 4), thickness)
            through = Cylinder(diameter / 2, thickness + 2)
            sink = Pos(0, 0, thickness / 2) * Cone(diameter / 2, sink_dia / 2, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - through - sink, {**p, "sink depth": depth, "plate thickness": thickness}
        diameter, depth = p["diameter"], p["depth"]
        thickness = depth + 6
        plate = Box(max(40.0, diameter * 4), max(40.0, diameter * 4), thickness)
        cutter = Pos(0, 0, thickness / 2) * Cylinder(diameter / 2, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        return plate - cutter, {**p, "plate thickness": thickness}

    if variant == "draft-bore":
        plate = Box(p["plate width"], p["plate height"], p["plate thickness"])
        cutter = Cylinder(p["diameter"] / 2, p["plate thickness"] + 2)
        return plate - cutter, p
    if variant == "draft-stepped-hole":
        thickness = p["plate thickness"]
        plate = Box(p["plate width"], p["plate height"], thickness)
        through_cutter = Cylinder(p["lower diameter"] / 2, thickness + 2)
        upper_center = thickness / 2 - p["upper depth"] / 2
        counter_cutter = Pos(0, 0, upper_center) * Cylinder(p["upper diameter"] / 2, p["upper depth"])
        return plate - through_cutter - counter_cutter, p
    if variant == "draft-tapered-hole":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        cutter = Cone(p["bottom diameter"] / 2, p["top diameter"] / 2, thickness)
        return plate - cutter, p
    if variant in {"draft-clearance-hole", "draft-reamed-hole"}:
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        cutter = Cylinder(p["diameter"] / 2, thickness + 2)
        return plate - cutter, p
    if variant == "draft-pilot-hole":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        cutter = Pos(0, 0, thickness / 2) * Cylinder(
            p["diameter"] / 2, p["depth"], align=(Align.CENTER, Align.CENTER, Align.MAX)
        )
        return plate - cutter, p
    if variant in {"draft-open-ended-slot", "draft-rectangular-cutout", "draft-rounded-rectangular-cutout"}:
        plate_width, plate_height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(plate_width, plate_height, thickness)
        if variant == "draft-open-ended-slot":
            length, width = p["overall length"], p["width"]
            cutter = Pos(plate_width / 2 - length / 2 + 0.5, 0, 0) * Box(length + 1, width, thickness + 2)
        elif variant == "draft-rectangular-cutout":
            cutter = Box(p["length"], p["width"], thickness + 2)
        else:
            profile = RectangleRounded(p["length"], p["width"], p["radius"])
            # The rounded sketch is extruded from z=0; centre it through the plate.
            cutter = Pos(0, 0, -(thickness + 2) / 2) * extrude(profile, amount=thickness + 2)
        return plate - cutter, p
    if variant in {"draft-u-notch", "draft-v-notch"}:
        plate_width, plate_height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        notch_width, notch_depth = p["notch width"], p["notch depth"]
        plate = Box(plate_width, plate_height, thickness)
        edge_y = plate_height / 2
        if variant == "draft-v-notch":
            profile = Polygon(
                (0, edge_y - notch_depth),
                (notch_width / 2, edge_y),
                (-notch_width / 2, edge_y),
            )
        else:
            radius = notch_width / 2
            arc_center_y = edge_y - notch_depth + radius
            straight_depth = notch_depth - radius
            # Union a straight open leg with a semicircular closed end.
            profile = Pos(0, arc_center_y + straight_depth / 2) * Rectangle(notch_width, straight_depth) + Pos(0, arc_center_y) * Circle(radius)
        cutter = Pos(0, 0, -(thickness + 2) / 2) * extrude(profile, amount=thickness + 2)
        return plate - cutter, p
    if variant == "draft-keyhole-slot":
        plate_width, plate_height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        radius = p["hole diameter"] / 2
        connector_length, connector_width = p["slot length"], p["slot width"]
        circle_center_y = plate_height / 2 - connector_length
        slot_center_y = plate_height / 2 - connector_length / 2
        profile = Pos(0, circle_center_y) * Circle(radius) + Pos(0, slot_center_y) * Rectangle(connector_width, connector_length)
        plate = Box(plate_width, plate_height, thickness)
        cutter = Pos(0, 0, -(thickness + 2) / 2) * extrude(profile, amount=thickness + 2)
        return plate - cutter, p
    if variant in {"draft-magnet-pocket", "draft-trench"}:
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        depth = p["depth"]
        center_z = thickness / 2 - depth / 2
        if variant == "draft-magnet-pocket":
            cutter = Pos(0, 0, center_z) * Cylinder(p["diameter"] / 2, depth)
        else:
            cutter = Pos(0, 0, center_z) * Box(p["length"], p["width"], depth)
        return plate - cutter, p
    if variant == "draft-counter-recess":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        outer_depth = p["outer depth"]
        outer_z = thickness / 2 - outer_depth / 2
        outer_cut = Pos(0, 0, outer_z) * Cylinder(p["outer diameter"] / 2, outer_depth)
        full_depth = outer_depth + p["additional depth"]
        inner_z = thickness / 2 - full_depth / 2
        inner_cut = Pos(0, 0, inner_z) * Cylinder(p["inner diameter"] / 2, full_depth)
        return plate - outer_cut - inner_cut, p
    if variant == "draft-collar":
        outer = Cylinder(p["outer diameter"] / 2, p["height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Cylinder(p["inner diameter"] / 2, p["height"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return outer - inner, p
    if variant == "draft-shoulder":
        base_length, upper_length = p["base length"], p["upper length"]
        base = Cylinder(p["base diameter"] / 2, base_length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        upper = Pos(0, 0, base_length) * Cylinder(p["upper diameter"] / 2, upper_length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + upper, p
    if variant in {"draft-dome", "draft-bump"}:
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        base = Box(width, height, thickness)
        radius, top_z = p["radius"], thickness / 2
        ball = Pos(0, 0, top_z) * Sphere(radius)
        clip = Pos(0, 0, top_z) * Box(2 * radius, 2 * radius, radius, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + (ball & clip), p
    if variant == "draft-rim":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        base = Box(width, height, thickness)
        rim_z = thickness / 2
        outer = Pos(0, 0, rim_z) * Cylinder(p["outer diameter"] / 2, p["height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Pos(0, 0, rim_z) * Cylinder(p["inner diameter"] / 2, p["height"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + (outer - inner), p
    if variant == "draft-web":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        base = Box(width, height, thickness)
        wall = Pos(0, 0, thickness / 2 + p["height"] / 2) * Box(p["length"], p["thickness"], p["height"])
        return base + wall, p
    if variant == "draft-step":
        width, depth, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        base = Box(width, depth, thickness)
        raised = Pos(0, 0, thickness / 2 + p["height"] / 2) * Box(p["width"], p["depth"], p["height"])
        return base + raised, p
    if variant == "draft-plinth":
        base = Box(p["base width"], p["base depth"], p["base height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        upper = Pos(0, 0, p["base height"]) * Box(p["upper width"], p["upper depth"], p["upper height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + upper, p
    if variant == "draft-hex-head-bolt":
        head = extrude(RegularPolygon(p["head across flats"] / math.sqrt(3), 6), p["head height"])
        shank = Cylinder(p["nominal diameter"] / 2, p["shank length"], align=(Align.CENTER, Align.CENTER, Align.MAX))
        return head + shank, p
    if variant == "draft-hex-nut":
        body = extrude(RegularPolygon(p["across flats"] / math.sqrt(3), 6), p["thickness"])
        bore = Cylinder(p["bore diameter"] / 2, p["thickness"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return body - bore, p
    if variant == "draft-flat-washer":
        outer = Cylinder(p["outer diameter"] / 2, p["thickness"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Cylinder(p["inner diameter"] / 2, p["thickness"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return outer - inner, p
    if variant == "draft-socket-head-cap-screw":
        shank = Cylinder(p["nominal diameter"] / 2, p["shank length"], align=(Align.CENTER, Align.CENTER, Align.MAX))
        head = Pos(0, 0, 0) * Cylinder(p["head diameter"] / 2, p["head height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        socket_profile = RegularPolygon(p["socket across flats"] / math.sqrt(3), 6)
        socket = Pos(0, 0, p["head height"] - p["socket depth"]) * extrude(socket_profile, p["socket depth"] + 1)
        return shank + head - socket, p
    if variant in {"draft-button-head-screw", "draft-flat-head-screw"}:
        diameter, head_diameter = p["nominal diameter"], p["head diameter"]
        shank = Cylinder(diameter / 2, p["shank length"], align=(Align.CENTER, Align.CENTER, Align.MAX))
        if variant == "draft-flat-head-screw":
            head = Cone(head_diameter / 2, diameter / 2, p["head height"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        else:
            cap_height = p["head height"]
            base_radius = head_diameter / 2
            sphere_radius = (base_radius**2 + cap_height**2) / (2 * cap_height)
            sphere_center = cap_height - sphere_radius
            sphere = Pos(0, 0, sphere_center) * Sphere(sphere_radius)
            cap_clip = Pos(0, 0, 0) * Box(head_diameter, head_diameter, cap_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
            head = sphere & cap_clip
        return shank + head, p
    if variant == "draft-square-nut":
        body = Box(p["across flats"], p["across flats"], p["thickness"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        bore = Cylinder(p["bore diameter"] / 2, p["thickness"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return body - bore, p
    if variant == "draft-fender-washer":
        outer = Cylinder(p["outer diameter"] / 2, p["thickness"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Cylinder(p["inner diameter"] / 2, p["thickness"] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return outer - inner, p
    if variant == "draft-flange-nut":
        af, bore_diameter = p["across flats"], p["bore diameter"]
        flange = Cylinder(p["flange diameter"] / 2, p["flange thickness"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        hex_body = Pos(0, 0, p["flange thickness"]) * extrude(RegularPolygon(af / math.sqrt(3), 6), p["hex height"])
        full_height = p["flange thickness"] + p["hex height"]
        through_bore = Cylinder(bore_diameter / 2, full_height + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return flange + hex_body - through_bore, p
    if variant in {"draft-slot", "draft-through-slot", "draft-blind-slot"}:
        length, width = p["overall length"], p["width"]
        thickness = p["plate thickness"]
        plate = Box(p["plate width"], p["plate height"], thickness)
        radius = width / 2
        end_offset = (length - width) / 2
        profile = Rectangle(length - width, width) + Pos(-end_offset, 0) * Circle(radius) + Pos(end_offset, 0) * Circle(radius)
        if variant == "draft-blind-slot":
            depth = p["depth"]
            cutter = Pos(0, 0, thickness / 2 - depth) * extrude(profile, amount=depth + 0.5)
        else:
            cutter = Pos(0, 0, -(thickness + 2) / 2) * extrude(profile, amount=thickness + 2)
        return plate - cutter, p
    if variant in {"draft-standoff", "draft-screw-boss", "draft-pin", "draft-post", "draft-pad", "draft-tab"}:
        width, depth, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, depth, thickness)
        base_z = thickness / 2
        if variant in {"draft-standoff", "draft-screw-boss"}:
            height = p["height"]
            outer = Pos(0, 0, base_z + height / 2) * Cylinder(p["outer diameter"] / 2, height)
            shape = plate + outer
            bore = Pos(0, 0, height / 2) * Cylinder(p["hole diameter"] / 2, thickness + height + 2)
            return shape - bore, p
        if variant in {"draft-pin", "draft-post"}:
            height = p["height"]
            pin = Pos(0, 0, base_z + height / 2) * Cylinder(p["diameter"] / 2, height)
        else:
            height = p["height"]
            pin = Pos(0, 0, base_z + height / 2) * Box(p["pad length"], p["pad width"], height)
        return plate + pin, p
    if variant in {"draft-open-pocket", "draft-stepped-pocket", "draft-face-groove", "draft-v-groove", "draft-square-groove", "draft-dovetail-groove", "draft-dovetail-slot"}:
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        if variant == "draft-open-pocket":
            length, pocket_width, depth = p["pocket length"], p["pocket width"], p["depth"]
            cutter = Pos(width / 2 - length / 2 + 0.5, 0, thickness / 2 - depth) * Box(length + 1, pocket_width, depth + 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            return plate - cutter, p
        if variant == "draft-stepped-pocket":
            upper = Pos(0, 0, thickness / 2 - p["upper depth"] / 2) * Box(p["upper length"], p["upper width"], p["upper depth"])
            full_depth = p["upper depth"] + p["additional depth"]
            lower = Pos(0, 0, thickness / 2 - full_depth / 2) * Box(p["lower length"], p["lower width"], full_depth)
            return plate - upper - lower, p
        if variant == "draft-face-groove":
            outer, inner, depth = p["outer diameter"], p["inner diameter"], p["depth"]
            center_z = thickness / 2 - depth / 2
            cutter = Pos(0, 0, center_z) * Cylinder(outer / 2, depth) - Pos(0, 0, center_z) * Cylinder(inner / 2, depth + 2)
            return plate - cutter, p
        depth = p["depth"]
        length = p["groove length"]
        groove_width = p.get("groove width", 0)
        top_z = thickness / 2
        if variant == "draft-square-groove":
            cutter = Pos(0, 0, top_z - depth / 2 + 0.25) * Box(length, groove_width, depth + 0.5)
        elif variant == "draft-v-groove":
            half_width = groove_width / 2
            half_length = length / 2
            section = [(-half_length, -half_width, top_z), (-half_length, half_width, top_z), (-half_length, 0, top_z - depth),
                       (half_length, -half_width, top_z), (half_length, half_width, top_z), (half_length, 0, top_z - depth)]
            cutter = ConvexPolyhedron(section)
        else:
            half_length = length / 2
            top_half, bottom_half = p["top width"] / 2, p["bottom width"] / 2
            section = [(-half_length, -top_half, top_z), (-half_length, top_half, top_z),
                       (-half_length, bottom_half, top_z - depth), (-half_length, -bottom_half, top_z - depth),
                       (half_length, -top_half, top_z), (half_length, top_half, top_z),
                       (half_length, bottom_half, top_z - depth), (half_length, -bottom_half, top_z - depth)]
            cutter = ConvexPolyhedron(section)
        return plate - cutter, p
    if variant == "draft-outside-corner-radius":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        vertical_edges = plate.edges().filter_by(Axis.Z)
        upper_right = max(vertical_edges, key=lambda edge: edge.center().X + edge.center().Y)
        return fillet([upper_right], p["radius"]), p
    if variant == "draft-inside-corner-radius":
        stock = Box(40, 40, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))
        pocket = Pos(10, 10, 4) * Box(20, 20, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))
        cut_stock = stock - pocket
        inside_edge = [edge for edge in cut_stock.edges().filter_by(Axis.Z)
                       if abs(edge.center().X) < 1e-5 and abs(edge.center().Y) < 1e-5]
        if len(inside_edge) != 1:
            raise ValueError(f"{entry['id']}: expected one concave pocket corner")
        return fillet(inside_edge, p["radius"]), {**p, "coupon width": 40.0, "coupon height": 40.0,
                                                   "coupon thickness": 12.0, "pocket width": 20.0,
                                                   "pocket depth": 20.0, "pocket depth z": 8.0}
    if variant == "draft-radiused-notch":
        stock = Box(40, 40, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))
        notch = Pos(0, 15, 0) * Box(10, 10, 14, align=(Align.CENTER, Align.CENTER, Align.MIN))
        cut_stock = stock - notch
        inside_edges = [edge for edge in cut_stock.edges().filter_by(Axis.Z)
                        if abs(abs(edge.center().X) - 5) < 1e-5 and abs(edge.center().Y - 10) < 1e-5]
        if len(inside_edges) != 2:
            raise ValueError(f"{entry['id']}: expected two concave notch corners")
        return fillet(inside_edges, p["radius"]), {**p, "coupon width": 40.0, "coupon height": 40.0,
                                                    "coupon thickness": 12.0, "notch width": 10.0,
                                                    "notch depth": 10.0}
    if variant == "draft-reverse-corner-radius":
        stock = Box(40, 40, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))
        corner_cut = Pos(20, 20, -1) * Cylinder(p["radius"], 14, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return stock - corner_cut, {**p, "coupon width": 40.0, "coupon height": 40.0,
                                    "coupon thickness": 12.0, "corner x": 20.0, "corner y": 20.0}
    if variant == "draft-dog-bone-relief":
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        length, notch_width, radius = p["notch length"], p["notch width"], p["relief radius"]
        plate = Box(width, height, thickness)
        corner_x, corner_y = width / 2 - length, height / 2 - notch_width
        corner_cut = Pos(width / 2 - length / 2 + 0.5, height / 2 - notch_width / 2 + 0.5, 0) * Box(length + 1, notch_width + 1, thickness + 2)
        relief = Pos(corner_x, corner_y, 0) * Cylinder(radius, thickness + 2)
        return plate - corner_cut - relief, p
    if variant in {"draft-clipped-corner", "draft-notched-corner", "draft-beveled-corner-3d", "draft-chamfered-vertex"}:
        width, height, thickness = p["plate width"], p["plate height"], p["plate thickness"]
        plate = Box(width, height, thickness)
        top_z = thickness / 2 + 1
        bottom_z = -thickness / 2 - 1
        if variant == "draft-clipped-corner":
            clip = p["clip width"]
            x, y = width / 2, height / 2
            vertices = [(x, y, bottom_z), (x - clip, y, bottom_z), (x, y - clip, bottom_z),
                        (x, y, top_z), (x - clip, y, top_z), (x, y - clip, top_z)]
            return plate - ConvexPolyhedron(vertices), p
        if variant in {"draft-beveled-corner-3d", "draft-chamfered-vertex"}:
            clip = p["clip size"]
            x, y, z = width / 2, height / 2, thickness / 2
            tetrahedron = ConvexPolyhedron([
                (x, y, z), (x - clip, y, z), (x, y - clip, z), (x, y, z - clip),
            ])
            return plate - tetrahedron, p
        length, notch_width = p["notch length"], p["notch width"]
        cutter = Pos(width / 2 - length / 2 + 0.5, height / 2 - notch_width / 2 + 0.5, 0) * Box(length + 1, notch_width + 1, thickness + 2)
        return plate - cutter, p

    if variant in {"draft-square-edge", "draft-eased-edge", "draft-half-bullnose", "draft-cove"}:
        length, width, height = p["length"], p["width"], p["height"]
        coupon = Box(length, width, height)
        if variant == "draft-square-edge":
            return coupon, p
        radius = p["radius"]
        if variant == "draft-eased-edge":
            return fillet(coupon.edges(), radius), p
        if variant == "draft-half-bullnose":
            # Round one full-length upper edge; the opposite and bottom edges
            # remain square, matching the named half-bullnose profile example.
            long_edges = coupon.edges().filter_by(Axis.X)
            upper_front = max(long_edges, key=lambda edge: edge.center().Y + edge.center().Z)
            return fillet([upper_front], radius), p
        # A quarter-cylinder cut from the upper/front corner forms a concave
        # cove along the coupon's full length.
        cutter = Pos(0, width / 2, height / 2) * Rot(0, 90, 0) * Cylinder(radius, length + 2)
        return coupon - cutter, p

    if variant == "draft-lipped-edge":
        length, width, thickness = p["length"], p["width"], p["thickness"]
        base = Box(length, width, thickness)
        lip = Pos(0, -width / 2 + p["lip thickness"] / 2, thickness / 2 + p["lip height"] / 2) * Box(length, p["lip thickness"], p["lip height"])
        return base + lip, p
    if variant == "draft-waterfall-edge":
        length, depth, thickness = p["length"], p["top depth"], p["top thickness"]
        top = Box(length, depth, thickness)
        edge_thickness, drop = p["edge thickness"], p["drop"]
        return_thickness = Pos(0, depth / 2 + edge_thickness / 2, thickness / 2 - drop / 2) * Box(length, edge_thickness, drop)
        return top + return_thickness, p
    if variant in {"draft-mitered-edge", "draft-stepped-edge", "draft-drip-edge"}:
        length, width, height = p["length"], p["width"], p["height"]
        coupon = Box(length, width, height)
        if variant == "draft-mitered-edge":
            long_edges = coupon.edges().filter_by(Axis.X)
            upper_front = max(long_edges, key=lambda edge: edge.center().Y + edge.center().Z)
            return chamfer([upper_front], p["chamfer width"]), p
        if variant == "draft-stepped-edge":
            step_width = p["step width"]
            top_z, front_y = height / 2, width / 2
            first_depth, second_depth = p["first step depth"], p["second step depth"]
            outer_cut = Pos(0, front_y - step_width / 2, top_z - first_depth / 2) * Box(length + 2, step_width, first_depth)
            inner_cut = Pos(0, front_y - 1.5 * step_width, top_z - second_depth / 2) * Box(length + 2, step_width, second_depth)
            return coupon - outer_cut - inner_cut, p
        radius = p["groove radius"]
        cutter = Pos(0, width / 2 - radius, -height / 2) * Rot(0, 90, 0) * Cylinder(radius, length + 2)
        return coupon - cutter, p

    if variant == "rounded-rectangle":
        width, radius = p["width"], p["corner radius"]
        height, thickness = width * 0.6, 8.0
        profile = RectangleRounded(width, height, radius)
        return extrude(profile, amount=thickness), {**p, "height": height, "thickness": thickness}
    if variant in {"stadium", "capsule", "prism", "trapezoid", "rhombus", "hexagon"}:
        if variant == "stadium":
            length, width = p["overall length"], p["width"]
            if length <= width:
                raise ValueError("Stadium overall length must exceed its width")
            if not math.isclose(p["straight length"], length-width, abs_tol=1e-6):
                raise ValueError("Stadium straight length must equal overall length minus width")
            if not math.isclose(p["end radius"], width/2, abs_tol=1e-6):
                raise ValueError("Stadium end radius must equal half the width")
            r = width / 2
            sketch = Rectangle(length - width, width) + Pos(-(length - width) / 2, 0) * Circle(r) + Pos((length - width) / 2, 0) * Circle(r)
            parameters, thickness = {**p}, 8.0
        elif variant == "capsule":
            length, diameter = p["overall length"], p["diameter"]
            if length <= diameter:
                raise ValueError("Capsule overall length must exceed its diameter")
            radius = diameter / 2
            sketch = Rectangle(length - diameter, diameter) + Pos(-(length - diameter) / 2, 0) * Circle(radius) + Pos((length - diameter) / 2, 0) * Circle(radius)
            parameters, thickness = {**p}, 8.0
        elif variant == "prism":
            length, base = p["length"], p["base"]
            # Equilateral end profile is the conventional neutral sample when
            # a separate triangle height is not supplied.
            height = base * math.sqrt(3) / 2
            sketch = Polygon((-base / 2, 0), (base / 2, 0), (0, height))
            parameters, thickness = {**p, "triangle height": height}, length
        elif variant == "trapezoid":
            width, height = p["overall width"], p["height"]
            sketch = Polygon((-width / 2, -height / 2), (width / 2, -height / 2), (width / 4, height / 2), (-width / 4, height / 2))
            parameters, thickness = {**p, "top width": width / 2}, 8.0
        elif variant == "rhombus":
            width, height = p["width"], p["height"]
            sketch = Polygon((0, -height / 2), (width / 2, 0), (0, height / 2), (-width / 2, 0))
            parameters, thickness = {**p}, 8.0
        else:
            diameter = p["diameter"]
            sketch = RegularPolygon(diameter / 2, 6)
            parameters, thickness = {**p}, 8.0
        return extrude(sketch, amount=thickness), {**parameters, "thickness": thickness}
    if variant == "annulus":
        outer, inner = p["outer diameter"], p["inner diameter"]
        thickness = 6.0
        return extrude(Circle(outer / 2) - Circle(inner / 2), amount=thickness), {**p, "thickness": thickness}
    if variant == "frustum":
        base, height = p["base diameter"], p["height"]
        top = base * 0.5  # explicit fixture proportion; sample dims remain base and height
        return Cone(base / 2, top / 2, height), {**p, "top diameter": top}
    if variant == "torus":
        return Torus(p["major radius"], p["tube radius"]), p
    if variant in {"i-section", "t-section", "channel", "angle"}:
        depth = p.get("overall depth", p.get("leg length"))
        width = p.get("flange width", p.get("leg length"))
        thickness = p.get("thickness", 4.0)
        length = 32.0
        web = Box(thickness, depth, length)
        if variant == "i-section":
            profile = web + Pos(0, depth / 2 - thickness / 2, 0) * Box(width, thickness, length) + Pos(0, -depth / 2 + thickness / 2, 0) * Box(width, thickness, length)
        elif variant == "t-section":
            profile = web + Pos(0, depth / 2 - thickness / 2, 0) * Box(width, thickness, length)
        elif variant == "channel":
            flange = Box(width, thickness, length)
            profile = web + Pos(width / 2 - thickness / 2, depth / 2 - thickness / 2, 0) * flange + Pos(width / 2 - thickness / 2, -depth / 2 + thickness / 2, 0) * flange
        else:
            profile = Box(depth, thickness, length) + Pos(-depth / 2 + thickness / 2, depth / 2 - thickness / 2, 0) * Box(thickness, depth, length)
        return profile, {**p, "wall thickness": thickness, "extrusion length": length}
    if variant in {"bevel", "chamfer", "fillet"}:
        if variant == "fillet":
            base = Box(p["base length"], p["base width"], p["base height"])
            shape = fillet(base.edges().filter_by(Axis.Z), p["radius"])
            return shape, p
        base = Box(40, 30, 12)
        if variant != "fillet":
            width = p["width"]
            candidates = list(base.edges().filter_by(Axis.X))
            edge = max(candidates, key=lambda e: e.center().Y + e.center().Z)
            shape = chamfer([edge], length=width)
        return shape, {**p, "base length": 40.0, "base width": 30.0, "base height": 12.0}
    if variant == "bullnose":
        radius, length = p["radius"], p["length"]
        roundover = Cylinder(radius, length, rotation=(0, 90, 0))
        backing = Box(length, 2 * radius, radius, align=(Align.CENTER, Align.CENTER, Align.MAX))
        return roundover + backing, {**p, "profile width": 2 * radius, "backing depth": radius}
    if variant in {"boss", "rib", "gusset", "pocket", "groove", "keyway", "t-slot", "linear", "circular"}:
        plate = Box(48, 40, 8)
        if variant == "boss":
            dia, height = p["diameter"], p["height"]
            shape = plate + Pos(0, 0, 4 + height / 2) * Cylinder(dia / 2, height)
            return shape, p
        if variant == "rib":
            shape = plate + Pos(0, 0, 4 + p["height"] / 2) * Box(36, p["thickness"], p["height"])
            return shape, {**p, "length": 36.0}
        if variant == "gusset":
            leg, thickness = p["leg"], p["thickness"]
            tri = Polygon((0, 0), (leg, 0), (0, leg))
            return plate + Pos(-24, -20, 4) * extrude(tri, amount=thickness), p
        if variant == "pocket":
            width, depth = p["width"], p["depth"]
            cutter = Pos(0, 0, 4) * Box(width, width * 0.75, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - cutter, {**p, "length": width * 0.75, "base thickness": 8.0}
        if variant == "groove":
            width, depth = p["width"], p["depth"]
            cutter = Pos(0, 0, 4) * Box(36, width, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - cutter, {**p, "length": 36.0, "base thickness": 8.0}
        if variant == "keyway":
            width, depth = p["width"], p["depth"]
            cutter = Pos(0, 0, 4) * Box(24, width, depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
            return plate - cutter, {**p, "length": 24.0, "base thickness": 8.0}
        if variant == "t-slot":
            opening, channel = p["opening width"], p["channel width"]
            lower = Pos(0, 0, 1) * Box(24, channel, 6)
            upper = Pos(0, 0, 4) * Box(24, opening, 8)
            return plate - lower - upper, p
        if variant == "linear":
            count, spacing = int(p["count"]), p["spacing"]
            shape = plate
            for i in range(count):
                shape += Pos((i - (count - 1) / 2) * spacing, 0, 5) * Cylinder(2, 10)
            return shape, p
        count, radius = int(p["count"]), p["pitch radius"]
        shape = plate
        for i in range(count):
            angle = 2 * math.pi * i / count
            shape += Pos(radius * math.cos(angle), radius * math.sin(angle), 5) * Cylinder(2, 10)
        return shape, p
    if variant == "bezel":
        opening, rim, height = p["opening width"], p["rim width"], p["rim height"]
        opening_height = 35.0
        housing = fillet(Box(80, 50, 16).edges().filter_by(Axis.Z), 3)
        opening_profile = RectangleRounded(opening, opening_height, 2)
        display_recess = Pos(0, 0, 7) * extrude(opening_profile, amount=1)
        rim_outer = Pos(0, 0, 8) * extrude(RectangleRounded(opening + 2*rim, opening_height + 2*rim, 2 + rim) - opening_profile, amount=height)
        return housing - display_recess + rim_outer, {**p, "opening height": opening_height, "housing length": 80.0, "housing width": 50.0, "housing height": 16.0, "outer corner radius": 3.0, "inner rim corner radius": 2.0, "display recess depth": 1.0}
    if variant == "bezel-setting":
        stone_diameter, rim_height = p["stone diameter"], p["rim height"]
        wall = 1.0
        base_thickness = 0.6
        lip_height = 0.5
        outer_radius = stone_diameter / 2 + wall
        bore_radius = stone_diameter / 2
        lip_opening_radius = bore_radius - 0.3
        base = Cylinder(outer_radius, base_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
        body = Pos(0, 0, base_thickness - 0.05) * Cylinder(outer_radius, rim_height + 0.05, align=(Align.CENTER, Align.CENTER, Align.MIN))
        body -= Pos(0, 0, base_thickness - 0.1) * Cylinder(bore_radius, rim_height + 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
        lip_z = base_thickness + rim_height - 0.05
        lip_outer = Pos(0, 0, lip_z) * Cylinder(outer_radius, lip_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        lip_inner = Pos(0, 0, lip_z - 0.01) * Cylinder(lip_opening_radius, lip_height + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + body + (lip_outer - lip_inner), {**p, "wall thickness": wall, "base thickness": base_thickness, "lip height": lip_height, "lip opening diameter": 2 * lip_opening_radius}
    if variant == "flange":
        height, bend_radius = p["height"], p["bend radius"]
        length, width, sheet_thickness = 40.0, 24.0, 1.5
        base = Box(length, width, sheet_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
        wall = Pos(0, -width / 2 + sheet_thickness / 2, 0) * Box(length, sheet_thickness, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        joined = base + wall
        bend_edge = min(
            joined.edges().filter_by(Axis.X),
            key=lambda edge: abs(edge.center().Y - (-width / 2 + sheet_thickness)) + abs(edge.center().Z - sheet_thickness),
        )
        shape = fillet([bend_edge], bend_radius)
        return shape, {**p, "sheet thickness": sheet_thickness, "base width": width, "length": length, "outside bend radius": bend_radius + sheet_thickness}
    if variant == "lip":
        projection, height = p["projection"], p["height"]
        base = Box(40, 30, 12)
        overlap = 0.1  # small BREP overlap avoids coincident-face seams at the base
        base_top = 6.0
        top_z = base_top + height
        lip_outer = Pos(0, 0, top_z - (height + overlap) / 2) * Box(40 + 2 * projection, 30 + 2 * projection, height + overlap)
        joined = base + lip_outer
        lip_opening = Pos(0, 0, base_top + height / 2) * Box(40, 30, height)
        return joined - lip_opening, {**p, "brep seam overlap": overlap}
    if variant == "weld":
        leg, length = p["leg size"], p["length"]
        weld_profile = Polygon((0, 0), (leg, 0), (0, leg))
        return extrude(weld_profile, amount=length), p
    if variant == "taper":
        length, angle = p["length"], p["angle"]
        base_width = 20.0
        top_width = base_width - 2 * length * math.tan(math.radians(angle))
        shape = loft([Rectangle(base_width, base_width), Pos(0, 0, length) * Rectangle(top_width, top_width)])
        return shape, {**p, "base width": base_width, "top width": top_width}
    if variant == "arch":
        span, rise = p["span"], p["rise"]
        depth, thickness = 8.0, 4.0
        if rise <= 0 or span <= 0:
            raise ValueError(f"{entry['id']}: span and rise must be positive")
        radius = (span**2 / 4 + rise**2) / (2 * rise)
        center_y = rise - radius
        inner_radius = radius - thickness
        if inner_radius <= abs(center_y):
            raise ValueError(f"{entry['id']}: rise is too shallow for the {thickness:g} mm fixture thickness")
        half_chord_inner = math.sqrt(inner_radius**2 - center_y**2)
        outer_left = math.degrees(math.atan2(-center_y, -span / 2))
        outer_right = math.degrees(math.atan2(-center_y, span / 2))
        inner_right = math.degrees(math.atan2(-center_y, half_chord_inner))
        inner_left = math.degrees(math.atan2(-center_y, -half_chord_inner))
        outer = CenterArc((0, center_y), radius, outer_left, outer_right - outer_left)
        close_right = Line(outer @ 1, (half_chord_inner, 0))
        inner = CenterArc((0, center_y), inner_radius, inner_right, inner_left - inner_right)
        close_left = Line((-half_chord_inner, 0), outer @ 0)
        profile = Face(Wire.combine([outer, close_right, inner, close_left])[0])
        solid = Pos(0, 0, depth) * extrude(profile, amount=depth)
        return solid, {**p, "depth": depth, "radial thickness": thickness, "outer radius": radius, "inner radius": inner_radius}
    if variant == "twist":
        length, rotation = p["length"], p["total rotation"]
        section_width = 20.0
        if length <= 0:
            raise ValueError(f"{entry['id']}: length must be positive")
        # Loft closely spaced, rotated section planes to approximate a twisted
        # extrusion while retaining one closed and measurable solid.
        steps = max(8, math.ceil(abs(rotation) / 5))
        sections = [
            Pos(0, 0, length * i / steps)
            * Rot(0, 0, rotation * i / steps)
            * Rectangle(section_width, section_width)
            for i in range(steps + 1)
        ]
        shape = loft(sections)
        return shape, {**p, "section width": section_width, "loft sections": steps + 1}
    if variant == "draft-angle":
        angle, height = p["angle"], p["wall height"]
        base_width = 24.0  # neutral wall fixture; draft angle and height are the sample dimensions
        top_width = base_width - 2 * height * math.tan(math.radians(angle))
        if top_width <= 0:
            raise ValueError("Draft angle and wall height leave no positive top width")
        shape = loft([Rectangle(base_width, base_width), Pos(0, 0, height) * Rectangle(top_width, top_width)])
        return shape, {**p, "base width": base_width, "top width": top_width}
    if variant == "thicken":
        thickness, span = p["wall thickness"], p["surface span"]
        height = 10.0
        outer = Box(span, span, height)
        inner_height = height - thickness
        inner = Pos(0, 0, thickness / 2) * Box(span - 2 * thickness, span - 2 * thickness, inner_height)
        return outer - inner, {**p, "surface depth": height, "bottom wall thickness": thickness}
    if variant == "face-offset":
        offset, length = p["offset"], p["base length"]
        base = Box(length, 30, 12)
        moved = Pos(length / 2 + offset / 2, 0, 0) * Box(offset, 30, 12)
        return base + moved, {**p, "base width": 30.0, "base height": 12.0}
    if variant == "snap-fit":
        arm_length, hook_depth = p["arm length"], p["hook depth"]
        base = Box(40, 12, 6)
        arm = Pos(0, 0, 3 + arm_length / 2) * Box(2, 2, arm_length)
        hook = Pos(1.5, 0, 3 + arm_length - 1) * Box(3, hook_depth, 2)
        return base + arm + hook, p
    raise ValueError(f"No reviewed geometry builder for {entry['id']} ({variant})")


def measure_and_export(entry: dict, destination: Path) -> dict:
    """Do not overwrite prior evidence with an export that fails its checks.

    geometry.json is the last commit marker. Readers also verify file hashes,
    so an interrupted file promotion cannot be accepted as current evidence.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{entry['id']}-", dir=destination.parent) as temporary:
        staged = Path(temporary)
        record = _measure_and_export(entry, staged)
        destination.mkdir(parents=True, exist_ok=True)
        for name in ("final.stl", "raw-export.stl"):
            source = staged / name
            if source.is_file():
                source.replace(destination / name)
        if record["exportCleanup"]["rawArtifact"] == "final.stl":
            (destination / "raw-export.stl").unlink(missing_ok=True)
        (staged / "geometry.json").replace(destination / "geometry.json")
    return record


def _measure_and_export(entry: dict, destination: Path) -> dict:
    source_signature = geometry_source_sha256(entry)
    shape, parameters = build(entry)
    is_surface = entry["variant"] in SURFACE_VARIANTS
    integrated_volume = entry['variant'] in SOLID_VARIANTS or entry['category'] in {'handle','freeform-lattice','power-transmission'}
    volume = None if is_surface else accurate_brep_volume(shape) if integrated_volume else shape.volume
    surface_area = shape.area if is_surface else None
    assembly = None if is_surface else assembly_measurements(shape, entry["id"])
    if (not shape.is_valid or (is_surface and (not math.isfinite(surface_area) or surface_area <= 0))
            or (not is_surface and (not math.isfinite(volume) or volume <= 0))):
        raise ValueError(f"{entry['id']}: build123d returned invalid BREP")
    destination.mkdir(parents=True, exist_ok=True)
    stl_path = destination / "final.stl"
    from build123d import export_stl
    if is_surface:
        export_stl(shape, str(stl_path), tolerance=0.01, angular_tolerance=0.05)
    elif entry["variant"] == "draft-pebble-form":
        # Non-uniformly scaled BSpline sphere needs tighter tessellation so
        # STL bounds stay well within 0.02 mm across OpenCascade platforms.
        export_stl(shape, str(stl_path), tolerance=0.0005, angular_tolerance=0.03)
    elif 'mesh tolerance' in parameters or entry['category'] in {'freeform-lattice','handle','spring-flexure','jewelry'}:
        tolerance=float(parameters.get('mesh tolerance',.002 if entry['category']=='jewelry' else .001))
        angular=float(parameters.get('mesh angular tolerance',.08 if entry['category']=='jewelry' else .05))
        if not all(math.isfinite(v) and v>0 for v in (tolerance,angular)):
            raise ValueError(f"{entry['id']}: mesh tessellation settings must be positive and finite")
        export_stl(shape,str(stl_path),tolerance=tolerance,angular_tolerance=angular)
    elif entry["variant"] == "draft-blind-tapped-hole":
        export_stl(shape, str(stl_path), tolerance=0.001, angular_tolerance=0.08)
    elif entry["variant"] in THREAD_VARIANTS:
        export_stl(shape, str(stl_path), tolerance=0.002, angular_tolerance=0.08)
    elif entry["variant"] in {"draft-helical-coil", "draft-compression-spring", "draft-helical-sweep"}:
        # The swept wire needs a modestly finer angular mesh than the default;
        # a full .03 tolerance creates unnecessary STL size and QA time.
        export_stl(shape, str(stl_path), tolerance=0.005, angular_tolerance=0.08)
    elif entry["variant"] in {"draft-scotia", "draft-ogee-arch", "draft-tudor-arch", "draft-basket-handle-arch"}:
        # Deep/inflected Bezier profiles need finer tessellation to keep
        # independent STL volume within the standard 0.3% bound.
        export_stl(shape, str(stl_path), tolerance=0.001, angular_tolerance=0.03)
    elif entry["variant"] in SOLID_VARIANTS | {"draft-prolate-spheroid", "draft-oblate-spheroid", "draft-oblique-cone", "draft-lens", "draft-barrel"}:
        # These lofted/revolved curved faces need a finer mesh to keep STL volume error low.
        export_stl(shape, str(stl_path), tolerance=0.001, angular_tolerance=0.03)
    else:
        export_stl(shape, str(stl_path), tolerance=0.01, angular_tolerance=0.1)
    mesh = trimesh.load_mesh(stl_path, force="mesh")
    if mesh.is_empty or not np.isfinite(mesh.vertices).all():
        raise ValueError(f"{entry['id']}: independent STL reload is empty or non-finite")
    nondegenerate = mesh.nondegenerate_faces()
    raw_hash = hashlib.sha256(stl_path.read_bytes()).hexdigest()
    raw_face_count, raw_closed = len(mesh.faces), bool(mesh.is_watertight)
    raw_volume = float(mesh.volume)
    removed_facets = int(np.count_nonzero(~nondegenerate))
    if not nondegenerate.all():
        (destination / 'raw-export.stl').write_bytes(stl_path.read_bytes())
        # OCC tessellates a pointed cone with one zero-area triangle at its
        # apex. Remove only that degenerate facet, then verify the file again.
        mesh.update_faces(nondegenerate)
        mesh.remove_unreferenced_vertices()
        mesh.merge_vertices()
        # Do not independently orient nested cavity shells outward: their
        # inward winding is what makes a hollow solid's signed volume correct.
        if not mesh.is_winding_consistent:
            mesh.fix_normals()
        mesh.export(stl_path)
        mesh = trimesh.load_mesh(stl_path, force="mesh")
    if is_surface and mesh.is_watertight:
        raise ValueError(f"{entry['id']}: surface STL unexpectedly became a closed solid")
    if not is_surface and not mesh.is_watertight:
        raise ValueError(f"{entry['id']}: independent STL reload is not watertight")
    bounds = [[round(float(v), 5) for v in row] for row in mesh.bounds]
    brep_box = shape.bounding_box()
    brep_bounds = [
        [round(float(v), 5) for v in (brep_box.min.X, brep_box.min.Y, brep_box.min.Z)],
        [round(float(v), 5) for v in (brep_box.max.X, brep_box.max.Y, brep_box.max.Z)],
    ]
    if not mesh.is_winding_consistent:
        raise ValueError(f"{entry['id']}: independent STL winding is inconsistent")
    if is_surface:
        if not math.isfinite(mesh.area) or mesh.area <= 0:
            raise ValueError(f"{entry['id']}: independent STL surface area is invalid")
        if abs(mesh.area - surface_area) > max(0.1, surface_area * 0.03):
            raise ValueError(f"{entry['id']}: STL surface area exceeds the allowed tessellation difference from the BREP")
    elif not math.isfinite(mesh.volume) or mesh.volume <= 0:
        raise ValueError(f"{entry['id']}: independent STL signed volume is invalid")
    bounds_drift = float(np.max(np.abs(mesh.bounds - np.asarray(brep_bounds))))
    if bounds_drift > 0.02:
        raise ValueError(
            f"{entry['id']}: STL bounds drift more than 0.02 mm from the BREP "
            f"(drift={bounds_drift:.5f} mm, stl={bounds}, brep={brep_bounds})"
        )
    volume_tolerance = 0.005 if entry["variant"] in {"helix", "spring", "draft-compression-spring", "draft-helical-coil"} else 0.003
    if not is_surface and abs(mesh.volume - volume) > max(2.0, volume * volume_tolerance):
        raise ValueError(f"{entry['id']}: STL volume exceeds the allowed tessellation difference from the BREP")
    result = {
        "id": entry["id"], "code": entry["code"], "variant": entry["variant"], "category": entry["category"],
        "geometryKind": "open-surface" if is_surface else "solid",
        "sourceSha256": source_signature,
        "source": "build123d OpenCascade BREP", "parameters": parameters,
        "assembly": assembly,
        "specificationReview": "Pending; mesh integrity and assembly checks do not establish vocabulary accuracy or physical fit",
        "units": "mm",
        "brepValid": True, "stlReload": "trimesh", "stlWatertight": bool(mesh.is_watertight),
        "boundsMm": bounds, "brepBoundsMm": brep_bounds,
        "brepVolumeMm3": round(float(volume), 5) if volume is not None else None,
        "brepVolumeMethod": "zero-thickness BREP face; volume is not applicable" if is_surface else "adaptive Gauss-Kronrod, relative error <= 1e-7" if integrated_volume else "OpenCascade mass properties",
        "brepSurfaceAreaMm2": round(float(surface_area), 5) if surface_area is not None else None,
        "stlVolumeMm3": round(float(mesh.volume), 5) if not is_surface else None,
        "stlSurfaceAreaMm2": round(float(mesh.area), 5) if is_surface else None,
        "exportCleanup": {
            "rawArtifact": "raw-export.stl" if removed_facets else "final.stl",
            "rawStlSha256": raw_hash, "rawFaceCount": int(raw_face_count),
            "rawWatertight": raw_closed,
            "rawVolumeMm3": round(raw_volume, 5) if not is_surface and math.isfinite(raw_volume) else None,
            "removedZeroAreaFacets": removed_facets,
            "finalFaceCount": int(len(mesh.faces)),
            "volumeChangeMm3": round(float(mesh.volume) - raw_volume, 8) if not is_surface and math.isfinite(raw_volume) else None,
            "surfaceAreaChangeMm2": round(float(mesh.area) - surface_area, 5) if is_surface else None,
        },
        "faceCount": int(len(mesh.faces)),
        "stlSha256": hashlib.sha256(stl_path.read_bytes()).hexdigest(),
        "artifact": "final.stl", "plateStatus": "measured-open-surface; render evidence tracked in manifest" if is_surface else "measured-cad-mesh; render evidence tracked in manifest",
    }
    if source_signature != geometry_source_sha256(entry):
        raise ValueError(f"{entry['id']}: builder source changed during export; rebuild this entry")
    (destination / "geometry.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", action="append", dest="ids", help="Entry id; repeatable. Default: all supported entries.")
    parser.add_argument("--force", action="store_true", help="Remeasure and export selected solids even if their source and artifacts are unchanged")
    args = parser.parse_args()
    entries = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
    chosen = [e for e in entries if e["variant"] in SUPPORTED and (not args.ids or e["id"] in args.ids)]
    missing = set(args.ids or ()) - {e["id"] for e in chosen}
    if missing:
        print(f"No reviewed builder for: {', '.join(sorted(missing))}", file=sys.stderr)
        return 2
    result_by_id = {}
    retained_renders = {}
    retained_render_settings = {}
    old_manifest_path = OUTPUT / "manifest.json"
    if old_manifest_path.exists():
        old = json.loads(old_manifest_path.read_text())
        if old.get("sourceEntries") == "content/entries.yaml":
            current_entries = {entry["id"]: entry for entry in entries if entry["variant"] in SUPPORTED}
            result_by_id.update({
                record["id"]: record for record in old.get("entries", [])
                if record["id"] in current_entries
                and geometry_record_is_current(current_entries[record["id"]], record, OUTPUT / record["id"])
            })
            retained_render_settings = old.get("renderSettings", {})
            retained_renders.update({record["id"]: record for record in old.get("renders", [])})
    # Recover completed per-entry exports from an interrupted batch. The aggregate
    # manifest is written only after the selected batch completes successfully.
    for entry in chosen:
        if entry["id"] in result_by_id:
            continue
        record_path = OUTPUT / entry["id"] / "geometry.json"
        try:
            recovered = json.loads(record_path.read_text())
        except (OSError, ValueError):
            continue
        if recovered.get("id") == entry["id"] and geometry_record_is_current(entry, recovered, record_path.parent):
            result_by_id[entry["id"]] = recovered
    rebuilt = 0
    reused = 0
    for entry in chosen:
        if not args.force and entry["id"] in result_by_id:
            reused += 1
            continue
        result_by_id[entry["id"]] = measure_and_export(entry, OUTPUT / entry["id"])
        rebuilt += 1
    results = [result_by_id[key] for key in sorted(result_by_id)]
    built_ids = set(result_by_id)
    valid_renders = valid_render_records(retained_renders, results, OUTPUT)
    manifest=build_manifest(entries,results,list(valid_renders.values()),SUPPORTED,retained_render_settings)
    write_json_if_changed(OUTPUT / "manifest.json", manifest)
    print(f"Rebuilt and independently reloaded {rebuilt} geometries; reused {reused} unchanged models. {len(results)} measured models; {manifest['unsupportedCount']} entries remain SVG-only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
