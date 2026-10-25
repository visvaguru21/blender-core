"""Exact illustrative slots, cutouts and retained-tab knockout coupons.

Dimensions describe examples, not connector, grommet or manufacturing standards.
All plates are centred in XY, with their underside at Z=0.
"""
import math
from build123d import Align, Box, CenterArc, Circle, Face, Line, Pos, Rectangle, RectangleRounded, Rot, Wire, extrude

SLOT_VARIANTS = {'draft-' + name for name in (
    'arc-slot', 'window', 'port-cutout-slots', 'notch', 'relief-cut', 'kerf',
    'kerf-bending-pattern', 'knockout', 'access-opening', 'grommet-hole',
    'finger-hole', 'cable-slot', 'tab-slot', 'serpentine-slot', 'radial-slot')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stadium(length, width):
    require(length > width, 'slot length must exceed width')
    return (Rectangle(length - width, width)
            + Pos(-(length - width) / 2, 0) * Circle(width / 2)
            + Pos((length - width) / 2, 0) * Circle(width / 2))


def sector(radius, width, start, sweep):
    """Annular sector with radial ends; angles in degrees."""
    require(radius > width / 2, 'bend radius must exceed half the slot width')
    outer = CenterArc((0, 0), radius + width / 2, start, sweep)
    inner = CenterArc((0, 0), radius - width / 2, start + sweep, -sweep)
    return Face(Wire.combine([outer, Line(outer.end_point(), inner.start_point()),
                              inner, Line(inner.end_point(), outer.start_point())])[0])


def build_additional_slot(entry, p):
    name = entry['variant'].removeprefix('draft-')
    require(all(math.isfinite(v) and v > 0 for v in p.values()), 'dimensions must be positive and finite')
    width, height, thickness = p['plate width'], p['plate height'], p['plate thickness']
    plate = Box(width, height, thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    depth, z, open_edge = thickness + 2, -1, False

    if name in {'window', 'port-cutout-slots', 'access-opening', 'tab-slot'}:
        length, span, radius = p['opening length'], p['opening width'], p['corner radius']
        require(length < width and span < height and radius < min(length, span) / 2,
                'rounded opening must fit inside the plate')
        profile = RectangleRounded(length, span, radius)
    elif name in {'grommet-hole', 'finger-hole'}:
        diameter = p['hole diameter']
        require(diameter < min(width, height), 'hole must fit inside the plate')
        profile = Circle(diameter / 2)
    elif name in {'notch', 'relief-cut'}:
        span, reach = p['cut width'], p['cut depth']
        require(span < width and reach < height, 'edge cut must retain the plate')
        profile = Pos(0, height / 2 - reach / 2 + .5) * Rectangle(span, reach + 1)
        open_edge = True
    elif name == 'cable-slot':
        span, reach = p['slot width'], p['slot depth']
        require(span < width and span / 2 < reach < height, 'cable slot must retain the plate')
        cy = height / 2 - reach + span / 2
        profile = Pos(0, cy) * Circle(span / 2)
        profile += Pos(0, (cy + height / 2 + 1) / 2) * Rectangle(span, height / 2 + 1 - cy)
        open_edge = True
    elif name == 'kerf':
        span, reach = p['kerf width'], p['cut depth']
        require(span < width and reach < thickness, 'partial-depth kerf must leave a floor')
        profile = Rectangle(span, height + 2)
        depth, z, open_edge = reach + 1, thickness - reach, True
    elif name == 'kerf-bending-pattern':
        count, pitch, span, reach = p['count'], p['pitch'], p['kerf width'], p['cut length']
        require(count.is_integer() and count >= 2, 'kerf count must be an integer >= 2')
        require(span < pitch and (count - 1) * pitch + span < width and reach < height,
                'kerfs must retain edge ligaments and fit inside the plate')
        profile = None
        for index in range(int(count)):
            side = 1 if index % 2 == 0 else -1
            cut = Pos((index - (count - 1) / 2) * pitch,
                      side * (height / 2 - reach / 2 + .5)) * Rectangle(span, reach + 1)
            profile = cut if profile is None else profile + cut
        open_edge = True
    elif name == 'knockout':
        radius, span, bridge = p['disc diameter'] / 2, p['kerf width'], p['bridge angle']
        require(0 < bridge < 90 and 2 * (radius + span / 2) < min(width, height),
                'knockout must fit and retain two opposing bridges')
        profile = sector(radius, span, bridge / 2, 180 - bridge)
        profile += sector(radius, span, 180 + bridge / 2, 180 - bridge)
    elif name == 'arc-slot':
        radius, span, angle = p['centerline radius'], p['slot width'], p['sweep angle']
        require(0 < angle < 180, 'arc sweep must be between 0 and 180 degrees')
        start = 90 - angle / 2
        profile = sector(radius, span, start, angle)
        for endpoint in (start, start + angle):
            a = math.radians(endpoint)
            profile += Pos(radius * math.cos(a), radius * math.sin(a)) * Circle(span / 2)
    elif name == 'radial-slot':
        length, span, radius, angle = p['overall length'], p['slot width'], p['center radius'], p['angle']
        require(angle < 360, 'radial slot angle must be below 360 degrees')
        profile = Rot(0, 0, angle) * Pos(radius, 0) * stadium(length, span)
    elif name == 'serpentine-slot':
        reach, pitch, span, count = p['straight length'], p['pitch'], p['slot width'], p['leg count']
        require(count.is_integer() and count >= 2 and span < pitch,
                'serpentine needs an integer leg count and separated legs')
        profile = None
        for index in range(int(count)):
            x = (index - (count - 1) / 2) * pitch
            leg = Pos(x, 0) * Rectangle(span, reach)
            profile = leg if profile is None else profile + leg
            if index < count - 1:
                y = reach / 2 if index % 2 == 0 else -reach / 2
                bend = sector(pitch / 2, span, 0 if index % 2 == 0 else 180, 180)
                profile += Pos(x + pitch / 2, y) * bend
        for index, y in ((0, -reach / 2), (int(count) - 1, -reach / 2 if int(count) % 2 == 0 else reach / 2)):
            x = (index - (count - 1) / 2) * pitch
            profile += Pos(x, y) * Circle(span / 2)
    else:
        raise ValueError(f'unsupported slot: {name}')

    if not open_edge:
        bounds = profile.bounding_box()
        require(bounds.min.X > -width / 2 and bounds.max.X < width / 2
                and bounds.min.Y > -height / 2 and bounds.max.Y < height / 2,
                'opening must leave a ligament on every plate edge')
    result = plate - Pos(0, 0, z) * extrude(profile, amount=depth)
    require(result.is_valid and len(result.solids()) == 1, 'cut must produce one valid connected plate')
    return result, p
