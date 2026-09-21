"""Pure geometry contracts shared by planning and Blender execution (Z-up, world mm)."""

import hashlib
import json
import math


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def vector(value, name="vector"):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name} must contain three finite numbers")
    result = [float(x) for x in value]
    if not all(math.isfinite(x) for x in result):
        raise ValueError(f"{name} must contain three finite numbers")
    return result


def positive(value, name):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


def distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def segment_distance(p, a, b):
    delta = [y - x for x, y in zip(a, b)]
    length = sum(x * x for x in delta)
    t = (
        max(0, min(1, sum((x - y) * d for x, y, d in zip(p, a, delta)) / length))
        if length
        else 0
    )
    return distance(p, [x + t * d for x, d in zip(a, delta)])


def surface_region(
    vertices, triangles, triangle_index, barycentric, radius, protected=()
):
    """Geodesic vertex neighborhood: never jumps to a disconnected back surface."""
    import heapq

    radius = positive(radius, "radius_mm")
    if not isinstance(triangle_index, int) or not 0 <= triangle_index < len(triangles):
        raise ValueError("Surface triangle is missing; select again")
    weights = vector(barycentric, "barycentric")
    if min(weights) < 0 or abs(sum(weights) - 1) > 1e-6:
        raise ValueError("Invalid barycentric coordinates")
    tri = triangles[triangle_index]
    point = [
        sum(vertices[index][axis] * w for index, w in zip(tri, weights))
        for axis in range(3)
    ]
    adjacency = [set() for _ in vertices]
    for a, b, c in triangles:
        adjacency[a].update((b, c))
        adjacency[b].update((a, c))
        adjacency[c].update((a, b))
    queue = [(distance(vertices[i], point), i) for i in tri]
    heapq.heapify(queue)
    lengths = {}
    blocked = set(protected)
    while queue:
        d, i = heapq.heappop(queue)
        if d >= radius or i in lengths or i in blocked:
            continue
        lengths[i] = d
        for j in adjacency[i]:
            if j not in lengths:
                heapq.heappush(queue, (d + distance(vertices[i], vertices[j]), j))
    return point, {i: (1 - d / radius) ** 2 for i, d in lengths.items()}
