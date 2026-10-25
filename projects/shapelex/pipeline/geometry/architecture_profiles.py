"""Reusable exact profile extrusions for architectural molding examples."""
from __future__ import annotations

import math
from build123d import Align, Axis, Bezier, Box, Circle, Cylinder, Face, Line, Pos, Rectangle, Sphere, ThreePointArc, Wire, extrude

MOLDING_VARIANTS = {
    "draft-quarter-round", "draft-cove-molding", "draft-ovolo-molding",
    "draft-cavetto", "draft-torus-molding", "draft-astragal",
    "draft-fillet-molding-band",
}

CURVED_MOLDING_VARIANTS = {"draft-cyma-recta", "draft-cyma-reversa", "draft-scotia"}
DENTIL_VARIANTS = {"draft-dentil-molding"}
RECTANGULAR_TRIM_VARIANTS = {
    "draft-crown-molding", "draft-cornice", "draft-baseboard", "draft-chair-rail",
    "draft-picture-rail", "draft-casing", "draft-plinth-block", "draft-frieze",
    "draft-fascia", "draft-sill",
}
ARCHITECTURE_PROFILE_VARIANTS = MOLDING_VARIANTS | CURVED_MOLDING_VARIANTS | DENTIL_VARIANTS | RECTANGULAR_TRIM_VARIANTS
ARCH_VARIANTS = {
    "draft-semicircular-arch", "draft-segmental-arch", "draft-pointed-arch",
    "draft-lancet-arch", "draft-ogee-arch", "draft-horseshoe-arch",
    "draft-elliptical-arch", "draft-tudor-arch", "draft-flat-arch",
    "draft-basket-handle-arch", "draft-parabolic-arch",
}
COLUMN_VARIANTS = {
    "draft-column", "draft-fluted-column", "draft-capital", "draft-column-base",
    "draft-pilaster", "draft-balustrade", "draft-baluster", "draft-newel-post",
}
ARCHITECTURE_PROFILE_VARIANTS |= ARCH_VARIANTS
ARCHITECTURE_PROFILE_VARIANTS |= COLUMN_VARIANTS


def _arch_edges(variant: str, span: float, rise: float):
    """Build exact arc or cubic-Bézier outer/inner crown curves."""
    if variant in {"draft-semicircular-arch", "draft-segmental-arch", "draft-horseshoe-arch"}:
        return [ThreePointArc((0, 0), (span / 2, rise), (span, 0))]
    if variant in {"draft-pointed-arch", "draft-lancet-arch", "draft-tudor-arch"}:
        shoulder = rise * (0.48 if variant == "draft-tudor-arch" else 0.62)
        return [
            ThreePointArc((0, 0), (span * 0.22, shoulder), (span / 2, rise)),
            ThreePointArc((span / 2, rise), (span * 0.78, shoulder), (span, 0)),
        ]
    if variant in {"draft-elliptical-arch", "draft-parabolic-arch", "draft-basket-handle-arch"}:
        handle = {"draft-elliptical-arch": 0.55228475, "draft-parabolic-arch": 2 / 3,
                  "draft-basket-handle-arch": 0.4}[variant]
        return [
            Bezier((0, 0), (0, handle * rise), (span / 2 - handle * span / 2, rise), (span / 2, rise)),
            Bezier((span / 2, rise), (span / 2 + handle * span / 2, rise), (span, handle * rise), (span, 0)),
        ]
    if variant == "draft-ogee-arch":
        # Each half carries an inflected S curve into the shared apex.
        return [
            Bezier((0, 0), (0, rise * 0.9), (span * 0.42, rise * 0.45), (span / 2, rise)),
            Bezier((span / 2, rise), (span * 0.58, rise * 0.45), (span, rise * 0.9), (span, 0)),
        ]
    raise ValueError(f"Unknown architectural arch: {variant}")


def _arch_face(variant: str, span: float, rise: float):
    curves = _arch_edges(variant, span, rise)
    edges = [*curves, Line((span, 0), (0, 0))]
    return Face(Wire.combine(edges)[0])


def build_arch(entry: dict, p: dict):
    variant = entry["variant"]
    span, rise = p["span"], p["rise"]
    wall, depth = p["wall thickness"], p["depth"]
    if not all(math.isfinite(value) and value > 0 for value in (span, rise, wall, depth)):
        raise ValueError(f"{entry['id']}: span, rise, wall thickness and depth must be finite and positive")
    if 2 * wall >= span or wall >= rise:
        raise ValueError(f"{entry['id']}: wall thickness must leave a nonzero opening")
    if variant == "draft-semicircular-arch" and abs(rise - span / 2) > 1e-6:
        raise ValueError(f"{entry['id']}: a semicircular arch requires rise = span / 2")
    if variant == "draft-flat-arch":
        outer = Pos(span / 2, rise / 2) * Rectangle(span, rise)
        opening = Pos(span / 2, (rise - wall) / 2) * Rectangle(span - 2 * wall, rise - wall)
    else:
        outer = _arch_face(variant, span, rise)
        opening = Pos(wall, 0) * _arch_face(variant, span - 2 * wall, rise - wall)
    profile = outer - opening
    shape = extrude(profile, amount=depth)
    if variant != "draft-flat-arch":
        shape = Pos(0, 0, depth) * shape
    return shape, {**p, "outer curve": variant.removeprefix("draft-")}


def build_architectural_member(entry: dict, p: dict):
    """Build dimensioned column, baluster, railing and wall-member examples."""
    variant = entry["variant"]
    minimum = [value for value in p.values() if isinstance(value, (int, float))]
    if not all(math.isfinite(value) and value > 0 for value in minimum):
        raise ValueError(f"{entry['id']}: member dimensions must be finite and positive")

    if variant in {"draft-column", "draft-fluted-column"}:
        height = p["height"]
        shaft_r, base_r, capital_r = p["shaft diameter"] / 2, p["base diameter"] / 2, p["capital diameter"] / 2
        base_h, cap_h = p["base height"], p["capital height"]
        if base_r <= shaft_r or capital_r <= shaft_r or base_h + cap_h >= height:
            raise ValueError(f"{entry['id']}: base/capital must exceed the shaft and fit the height")
        base = Cylinder(base_r, base_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        shaft_h = height - base_h - cap_h
        shaft = Pos(0, 0, base_h - 0.1) * Cylinder(shaft_r, shaft_h + 0.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        capital = Pos(0, 0, height - cap_h) * Cylinder(capital_r, cap_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        shape = base + shaft + capital
        if variant == "draft-fluted-column":
            groove_r = shaft_r * 0.16
            flute_h = shaft_h - 0.4
            for index in range(8):
                angle = 2 * math.pi * index / 8
                cutter = Pos(shaft_r * 0.9 * math.cos(angle), shaft_r * 0.9 * math.sin(angle), base_h + 0.2) * Cylinder(
                    groove_r, flute_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
                )
                shape = shape - cutter
        return shape, {**p, "flute count": 8 if variant == "draft-fluted-column" else 0}

    if variant in {"draft-column-base", "draft-capital"}:
        lower_r, upper_r = p["lower diameter"] / 2, p["upper diameter"] / 2
        height = p["height"]
        ledge_h = p["ledge height"]
        if ledge_h >= height or abs(lower_r - upper_r) < 0.1:
            raise ValueError(f"{entry['id']}: diameters must differ and ledge height must fit")
        lower = Cylinder(lower_r, ledge_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        upper = Pos(0, 0, ledge_h - 0.1) * Cylinder(upper_r, height - ledge_h + 0.1, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return lower + upper, p

    if variant == "draft-pilaster":
        shape = Box(p["width"], p["projection"], p["height"], align=(Align.CENTER, Align.MIN, Align.MIN))
        return shape, p

    if variant == "draft-newel-post":
        width, depth, height = p["width"], p["depth"], p["height"]
        base_h, cap_h = p["base height"], p["cap height"]
        if base_h + cap_h >= height:
            raise ValueError(f"{entry['id']}: base and cap must fit inside the post height")
        base = Box(width, depth, base_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        shaft = Pos(0, 0, base_h - 0.1) * Box(width * 0.7, depth * 0.7, height - base_h - cap_h + 0.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        cap = Pos(0, 0, height - cap_h) * Box(width, depth, cap_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + shaft + cap, p

    if variant == "draft-baluster":
        height, base_h = p["height"], p["base height"]
        base_r, shaft_r, bulb_r = p["base diameter"] / 2, p["shaft diameter"] / 2, p["bulb diameter"] / 2
        if base_r <= shaft_r or bulb_r <= shaft_r or base_h >= height / 3:
            raise ValueError(f"{entry['id']}: bulb/base must be wider than shaft and base height must fit")
        base = Cylinder(base_r, base_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        shaft = Pos(0, 0, base_h - 0.1) * Cylinder(shaft_r, height - 2 * base_h + 0.2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        bulb = Pos(0, 0, height / 2) * Sphere(bulb_r)
        top = Pos(0, 0, height - base_h) * Cylinder(base_r, base_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return base + shaft + bulb + top, p

    if variant == "draft-balustrade":
        length, height = p["rail length"], p["height"]
        thickness, width, spacing = p["rail thickness"], p["baluster width"], p["baluster spacing"]
        if spacing <= width or height <= 2 * thickness or length < 2 * spacing:
            raise ValueError(f"{entry['id']}: spacing, rails and baluster width do not fit the railing")
        lower = Pos(0, 0, thickness / 2) * Box(length, thickness, thickness)
        upper = Pos(0, 0, height - thickness / 2) * Box(length, thickness, thickness)
        count = int(length // spacing) + 1
        shape = lower + upper
        for index in range(count):
            x = -length / 2 + index * length / (count - 1)
            baluster = Pos(x, 0, height / 2) * Box(width, thickness * 0.65, height - thickness + 0.2)
            shape = shape + baluster
        return shape, {**p, "baluster count": count}

    raise ValueError(f"Unknown architectural member: {variant}")


def build_molding_profile(entry: dict, p: dict):
    """Extrude a dimensioned 2D molding section along its stated length.

    Profiles use a shared Radius x Radius section for quarter-round, ovolo,
    cove, and cavetto terms; bead moldings use a semicircle. The fillet band
    uses its own width and height dimensions. These are illustrative CAD
    examples, and the source catalogue records remain draft-imported.
    """
    variant = entry["variant"]
    if variant in ARCH_VARIANTS:
        return build_arch(entry, p)
    if variant in COLUMN_VARIANTS:
        return build_architectural_member(entry, p)
    length = p["molding length"]
    if not math.isfinite(length) or length <= 0:
        raise ValueError(f"{entry['id']}: molding length must be finite and positive")

    if variant in RECTANGULAR_TRIM_VARIANTS:
        width, height = p["profile width"], p["profile height"]
        if not all(math.isfinite(v) and v > 0 for v in (width, height)):
            raise ValueError(f"{entry['id']}: profile width and height must be finite and positive")
        profile = Rectangle(width, height)
        return extrude(profile, amount=length), {**p, "profile": "rectangular trim section"}

    if variant in DENTIL_VARIANTS:
        width, gap = p["block width"], p["block gap"]
        height, projection = p["block height"], p["projection"]
        if not all(math.isfinite(v) and v > 0 for v in (width, height, projection)) or not math.isfinite(gap) or gap < 0:
            raise ValueError(f"{entry['id']}: block width, height, projection and gap must be finite and positive (gap may be zero)")
        if width + gap > length:
            raise ValueError(f"{entry['id']}: at least one complete dentil must fit the molding length")
        count = int((length + gap) // (width + gap))
        base_height = height * 0.35
        rail = Pos(0, -height / 2 + base_height / 2, 0) * Box(projection, base_height, length)
        blocks = []
        start = -length / 2 + width / 2
        for index in range(count):
            z = start + index * (width + gap)
            block = Pos(0, base_height / 2 - 0.1, z) * Box(projection, height - base_height + 0.2, width)
            blocks.append(block)
        shape = rail
        for block in blocks:
            shape = shape + block
        return shape, {**p, "profile": "repeated dentils on continuous rail", "dentil count": count}

    if variant in CURVED_MOLDING_VARIANTS:
        radius = p["radius"]
        if not math.isfinite(radius) or radius <= 0:
            raise ValueError(f"{entry['id']}: radius must be finite and positive")
        if variant in {"draft-cyma-recta", "draft-cyma-reversa"}:
            if variant == "draft-cyma-recta":
                profile_curve = Bezier((0, 0), (0, 2 * radius), (radius, 0), (radius, 2 * radius))
                profile_name = "cyma recta S-curve"
            else:
                profile_curve = Bezier((0, 0), (radius, 0), (0, 2 * radius), (radius, 2 * radius))
                profile_name = "cyma reversa S-curve"
            lower_right = (radius, 0)
            profile = Face(Wire.combine([
                profile_curve, Line(profile_curve.end_point(), lower_right),
                Line(lower_right, profile_curve.start_point()),
            ])[0])
        else:
            # A concave cove cut into a rectangular backing lip, with the
            # radius and its 2R depth represented by an exact cubic section.
            profile_curve = Bezier((0, 0), (0, -2 * radius), (2 * radius, -2 * radius), (2 * radius, 0))
            bottom_left, bottom_right = (0, -2 * radius), (2 * radius, -2 * radius)
            profile = Face(Wire.combine([
                profile_curve, Line(profile_curve.end_point(), bottom_right),
                Line(bottom_right, bottom_left), Line(bottom_left, profile_curve.start_point()),
            ])[0])
            profile_name = "deep concave scotia"
        # These explicitly closed Bezier wires are clockwise in XY, so their
        # positive extrusion runs toward -Z. Shift the result to the same
        # [0, length] run convention as the other profile examples.
        return Pos(0, 0, length) * extrude(profile, amount=length), {**p, "profile": profile_name}

    if variant == "draft-fillet-molding-band":
        width, height = p["band width"], p["band height"]
        if not all(math.isfinite(v) and v > 0 for v in (width, height)):
            raise ValueError(f"{entry['id']}: band width and height must be finite and positive")
        profile = Rectangle(width, height)
        return extrude(profile, amount=length), {**p, "profile": "rectangular band"}

    radius = p["radius"]
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError(f"{entry['id']}: radius must be finite and positive")

    if variant in {"draft-quarter-round", "draft-ovolo-molding"}:
        # Convex quarter-circle section in the positive XY quadrant.
        profile = Circle(radius) & (Pos(radius / 2, radius / 2) * Rectangle(radius, radius))
        profile_name = "convex quarter-circle"
    elif variant in {"draft-cove-molding", "draft-cavetto"}:
        # Concave quadrant cut from a square, tangent to both outer faces.
        square = Pos(radius / 2, radius / 2) * Rectangle(radius, radius)
        profile = square - (Pos(radius, radius) * Circle(radius))
        profile_name = "concave quarter-circle"
    elif variant in {"draft-torus-molding", "draft-astragal"}:
        # A semicircular bead profile; extrusion represents its straight run.
        profile = Circle(radius) & (Pos(0, radius / 2) * Rectangle(2 * radius, radius))
        profile_name = "semicircular bead"
    else:
        raise ValueError(f"Unknown molding profile: {variant}")
    return extrude(profile, amount=length), {**p, "profile": profile_name}
