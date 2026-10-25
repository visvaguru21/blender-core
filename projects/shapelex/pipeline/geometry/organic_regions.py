"""Deterministic sampled outlines for the remaining planar catalogue forms.

The polygon sampling is part of the geometry definition: curved silhouettes
are sampled densely enough that the maximum chord error at the 40 mm plate
scale is below 0.01 mm, then exported and rendered from the same STL.
"""
from __future__ import annotations

import math
from build123d import Polygon, extrude

ORGANIC_NAMES = {
    "oval", "ovoid", "rounded-triangle", "pentagram", "hexagram", "heart",
    "teardrop", "keyhole-shape", "superellipse", "squircle", "trefoil",
    "quatrefoil", "lobed-shape", "scalloped-circle", "gear-outline-2d",
    "arbelos", "salinon", "rounded-polygon",
}
ORGANIC_VARIANTS = ORGANIC_NAMES | {"draft-" + name for name in ORGANIC_NAMES}


def _rescale(points: list[tuple[float, float]], width: float, height: float) -> list[tuple[float, float]]:
    min_x, max_x = min(x for x, _ in points), max(x for x, _ in points)
    min_y, max_y = min(y for _, y in points), max(y for _, y in points)
    if max_x <= min_x or max_y <= min_y:
        raise ValueError("Outline must have nonzero width and height")
    sx, sy = width / (max_x - min_x), height / (max_y - min_y)
    return [((x - (max_x + min_x) / 2) * sx, (y - (max_y + min_y) / 2) * sy) for x, y in points]


def _round_corners(vertices: list[tuple[float, float]], radius: float, steps: int = 12) -> list[tuple[float, float]]:
    result: list[tuple[float, float]] = []
    for i, (x, y) in enumerate(vertices):
        prev, nxt = vertices[i - 1], vertices[(i + 1) % len(vertices)]
        u = (prev[0] - x, prev[1] - y)
        v = (nxt[0] - x, nxt[1] - y)
        lu, lv = math.hypot(*u), math.hypot(*v)
        u, v = (u[0] / lu, u[1] / lu), (v[0] / lv, v[1] / lv)
        dot = max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))
        half = math.acos(dot) / 2
        setback = radius / math.tan(half)
        if setback >= min(lu, lv):
            raise ValueError("Corner radius consumes an adjacent polygon edge")
        a = (x + u[0] * setback, y + u[1] * setback)
        b = (x + v[0] * setback, y + v[1] * setback)
        direction = (u[0] + v[0], u[1] + v[1])
        norm = math.hypot(*direction)
        center_distance = radius / math.sin(half)
        c = (x + direction[0] / norm * center_distance, y + direction[1] / norm * center_distance)
        aa, ab = math.atan2(a[1] - c[1], a[0] - c[0]), math.atan2(b[1] - c[1], b[0] - c[0])
        sweep = (ab - aa) % (2 * math.pi)
        if sweep > math.pi:
            sweep -= 2 * math.pi
        for j in range(steps + 1):
            angle = aa + sweep * j / steps
            result.append((c[0] + radius * math.cos(angle), c[1] + radius * math.sin(angle)))
    return result


def _outline(name: str, width: float, height: float) -> list[tuple[float, float]]:
    n = 2048
    tau = 2 * math.pi
    if name in {"oval", "superellipse", "squircle"}:
        exponent = {"oval": 2.5, "superellipse": 3.0, "squircle": 4.0}[name]
        power = 2 / exponent
        points = [(math.copysign(abs(math.cos(tau * i / n)) ** power, math.cos(tau * i / n)),
                   math.copysign(abs(math.sin(tau * i / n)) ** power, math.sin(tau * i / n))) for i in range(n)]
    elif name == "ovoid":
        points = [(math.cos(tau * i / n), math.sin(tau * i / n) * (0.76 + 0.24 * math.sin(tau * i / n))) for i in range(n)]
    elif name == "rounded-triangle":
        points = _round_corners([(0, 1), (-math.sqrt(3) / 2, -0.5), (math.sqrt(3) / 2, -0.5)], 0.09, 64)
    elif name in {"pentagram", "hexagram"}:
        points_n = 5 if name == "pentagram" else 6
        points = [((1 if i % 2 == 0 else 0.43) * math.cos(math.pi / 2 + i * math.pi / points_n),
                   (1 if i % 2 == 0 else 0.43) * math.sin(math.pi / 2 + i * math.pi / points_n)) for i in range(points_n * 2)]
    elif name == "heart":
        points = [(16 * math.sin(tau * i / n) ** 3,
                   13 * math.cos(tau * i / n) - 5 * math.cos(2 * tau * i / n) - 2 * math.cos(3 * tau * i / n) - math.cos(4 * tau * i / n)) for i in range(n)]
    elif name == "teardrop":
        points = [(math.cos(tau * i / n) * (1 + math.cos(tau * i / n)) / 2,
                   math.sin(tau * i / n) * (1 + math.cos(tau * i / n)) / 2) for i in range(n)]
    elif name == "keyhole-shape":
        # A round head flows into a narrow stem with a semicircular toe.
        points = []
        for i in range(161):
            a = math.radians(210 - 240 * i / 160)
            points.append((0.52 * math.cos(a), 0.30 + 0.52 * math.sin(a)))
        points.extend([(0.24, 0.04), (0.24, -0.70)])
        for i in range(1, 65):
            a = math.pi * i / 64
            points.append((0.24 * math.cos(a), -0.70 - 0.24 * math.sin(a)))
        points.extend([(-0.24, 0.04)])
    elif name in {"trefoil", "quatrefoil", "lobed-shape", "scalloped-circle"}:
        lobes, amplitude = {"trefoil": (3, 0.18), "quatrefoil": (4, 0.16), "lobed-shape": (6, 0.12), "scalloped-circle": (12, 0.065)}[name]
        points = []
        for i in range(n):
            a = tau * i / n
            r = 1 + amplitude * math.cos(lobes * a)
            points.append((r * math.cos(a), r * math.sin(a)))
    elif name == "gear-outline-2d":
        points = []
        teeth = 12
        # Four stations per tooth approximate a conventional flat-topped tooth.
        for i in range(teeth * 4):
            a = tau * i / (teeth * 4)
            r = (1.0, 1.0, 0.78, 0.78)[i % 4]
            points.append((r * math.cos(a), r * math.sin(a)))
    elif name == "arbelos":
        # Boundary: one upper semicircle and two adjoining inner semicircles.
        points = [(math.cos(math.pi - math.pi * i / 256), math.sin(math.pi - math.pi * i / 256)) for i in range(257)]
        points.extend([(0.5 * math.cos(math.pi * i / 128) + 0.5, 0.5 * math.sin(math.pi * i / 128)) for i in range(129)])
        points.extend([(0.5 * math.cos(math.pi * i / 128) - 0.5, 0.5 * math.sin(math.pi * i / 128)) for i in range(129)])
    elif name == "salinon":
        # Large upper arc, two smaller upper side arcs, and one lower central arc.
        points = [(math.cos(math.pi - math.pi * i / 256), math.sin(math.pi - math.pi * i / 256)) for i in range(257)]
        for center, radius, sign in ((0.625, 0.375, 1), (0, 0.25, -1), (-0.625, 0.375, 1)):
            points.extend([(center + radius * math.cos(math.pi * i / 128), sign * radius * math.sin(math.pi * i / 128)) for i in range(129)])
    elif name == "rounded-polygon":
        verts = [(math.cos(math.pi / 6 + tau * i / 6), math.sin(math.pi / 6 + tau * i / 6)) for i in range(6)]
        points = _round_corners(verts, 0.10, 48)
    else:
        raise ValueError(f"Unsupported planar outline: {name}")
    unique = []
    for point in points:
        if not unique or math.dist(point, unique[-1]) > 1e-10:
            unique.append(point)
    scaled = _rescale(unique, width, height)
    # OCC's STL mesher tolerance is 0.01 mm. Remove shorter adjacent chords
    # before constructing the wire so cusp samples do not collapse on export.
    min_x, max_x = min(x for x, _ in scaled), max(x for x, _ in scaled)
    min_y, max_y = min(y for _, y in scaled), max(y for _, y in scaled)
    filtered = []
    for point in scaled:
        extremum = point[0] in {min_x, max_x} or point[1] in {min_y, max_y}
        if not filtered or math.dist(point, filtered[-1]) >= 0.02 or extremum:
            filtered.append(point)
    if math.dist(filtered[0], filtered[-1]) < 0.02:
        filtered.pop()
    return filtered


def build_organic_region(entry: dict, p: dict):
    name = entry["variant"].removeprefix("draft-")
    if name not in ORGANIC_NAMES:
        raise ValueError("Unsupported planar outline")
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError("Planar dimensions must be positive and finite")
    if name in {"arbelos", "salinon"}:
        diameter = p["overall diameter"]
        width, height = diameter, diameter / (2 if name == "arbelos" else 8 / 5)
    elif name == "scalloped-circle":
        width = height = p["overall diameter"]
    else:
        width, height = p["width"], p["height"]
    outline = _outline(name, width, height)
    profile = Polygon(*outline, align=None)
    solid = extrude(profile, amount=1, dir=(0, 0, 1))
    if not solid.is_valid or len(solid.solids()) != 1:
        raise ValueError("Planar outline must enclose one valid connected solid")
    if name == "rounded-triangle":
        chord_error = max(width, height) * 0.09 * (1 - math.cos(math.pi / 64))
    elif name == "rounded-polygon":
        chord_error = max(width, height) * 0.10 * (1 - math.cos(math.pi / 48))
    elif name == "gear-outline-2d":
        chord_error = 0.0
    elif name in {"arbelos", "salinon"}:
        chord_error = max(width, height) * (1 - math.cos(math.pi / 256))
    else:
        chord_error = max(width, height) * (2 * math.pi / 2048) ** 2 * 12**2 / 8
    return solid, {**p, "profile sampling points": len(outline), "maximum chord error mm": round(chord_error, 6), "display extrusion thickness": 1.0}
