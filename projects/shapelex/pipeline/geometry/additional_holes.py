"""Illustrative plain, angled and intersecting hole coupons.

Threaded-hole variants are deliberately excluded until actual thread geometry
exists. Insert and interference dimensions are examples, not fit guidance.
"""
import math
from build123d import Align, Box, Cone, Cylinder, Pos, RegularPolygon, Rot, extrude

HOLE_VARIANTS = {'draft-' + name for name in (
    'hole-through-hole', 'counterdrill', 'back-spotface', 'tap-drill-hole',
    'cross-hole', 'angled-hole', 'press-fit-hole', 'heat-set-insert-hole',
    'nut-trap', 'drain-hole', 'vent-hole', 'pin-hole', 'center-hole', 'oblong-hole', 'through-hole')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def cylinder(radius, height, z=0, x=0, y=0):
    return Pos(x, y, z) * Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN))


def build_additional_hole(entry, p):
    name = entry['variant'].removeprefix('draft-')
    require(all(math.isfinite(v) and v > 0 for v in p.values()), 'dimensions must be positive and finite')
    width, depth, thick = p['plate width'], p['plate height'], p['plate thickness']
    plate = Box(width, depth, thick, align=(Align.CENTER, Align.CENTER, Align.MIN))
    diameter = p.get('hole diameter', p.get('slot width'))
    require(diameter < min(width, depth), 'hole must leave plate ligaments')
    radius = diameter / 2
    cutter = cylinder(radius, thick + 2, z=-1)
    if name == 'counterdrill':
        outer, head, cone_depth = p['counterdrill diameter'] / 2, p['straight depth'], p['cone depth']
        require(radius < outer < min(width, depth) / 2 and head + cone_depth < thick,
                'conical counterdrill must fit above the remaining bore')
        cutter += cylinder(outer, head + 1, z=thick - head)
        cutter += Pos(0, 0, thick - head - cone_depth) * Cone(radius, outer, cone_depth, align=(Align.CENTER, Align.CENTER, Align.MIN))
    elif name == 'back-spotface':
        outer, level = p['spotface diameter'] / 2, p['spotface depth']
        require(radius < outer < min(width, depth) / 2 and level < thick, 'back spotface must fit below the bore')
        cutter += cylinder(outer, level + 1, z=-1)
    elif name == 'cross-hole':
        require(diameter < thick, 'cross holes must intersect inside the stock')
        cutter += Pos(0, 0, thick / 2) * Rot(90, 0, 0) * Cylinder(radius, depth + 2)
    elif name == 'angled-hole':
        angle = p['axis angle']
        require(angle < 75 and thick / 2 * math.tan(math.radians(angle))
                + radius / math.cos(math.radians(angle)) < width / 2,
                'angled hole must exit the top and bottom inside the plate')
        cutter = Pos(0, 0, thick / 2) * Rot(0, angle, 0) * Cylinder(radius, 4 * max(width, depth, thick))
    elif name == 'heat-set-insert-hole':
        level, mouth, lead = p['hole depth'], p['mouth diameter'] / 2, p['lead depth']
        require(lead < level < thick and radius < mouth < min(width, depth) / 2,
                'insert pocket must retain a floor and tapered lead-in')
        cutter = cylinder(radius, level + 1, z=thick - level)
        cutter += Pos(0, 0, thick - lead) * Cone(radius, mouth, lead, align=(Align.CENTER, Align.CENTER, Align.MIN))
    elif name == 'nut-trap':
        flats, level = p['across flats'], p['trap depth']
        require(diameter < flats and 2 * flats / math.sqrt(3) < min(width, depth) and level < thick,
                'hex trap must fit and retain a floor around its bore')
        cutter += Pos(0, 0, thick - level) * extrude(RegularPolygon(flats / math.sqrt(3), 6), amount=level + 1)
    elif name == 'center-hole':
        outer, level, pilot = p['mouth diameter'] / 2, p['cone depth'], p['pilot depth']
        require(radius < outer < min(width, depth) / 2 and level < pilot < thick,
                'centre drill cone and pilot must retain a floor')
        cutter = cylinder(radius, pilot + 1, z=thick - pilot)
        cutter += Pos(0, 0, thick - level) * Cone(radius, outer, level, align=(Align.CENTER, Align.CENTER, Align.MIN))
    elif name == 'oblong-hole':
        from additional_slots import stadium
        length = p['overall length']
        require(length < width, 'oblong opening must fit inside the plate')
        cutter = Pos(0, 0, -1) * extrude(stadium(length, diameter), amount=thick + 2)
    elif name == 'drain-hole':
        x, y = p['x offset'], -p['y offset']
        require(x + radius < width / 2 and abs(y) + radius < depth / 2, 'drain hole must leave edge ligaments')
        cutter = cylinder(radius, thick + 2, z=-1, x=x, y=y)
    elif name == 'vent-hole':
        count, pitch = p['count'], p['pitch']
        require(count.is_integer() and count >= 1 and pitch > diameter
                and (count - 1) * pitch + diameter < width, 'vent holes must remain separate inside the plate')
        cutter = None
        for index in range(int(count)):
            hole = cylinder(radius, thick + 2, z=-1, x=(index - (count - 1) / 2) * pitch)
            cutter = hole if cutter is None else cutter + hole
    elif name == 'press-fit-hole':
        require(diameter < p['reference pin diameter'], 'illustrative interference bore must be smaller than its reference pin')
    elif name not in {'hole-through-hole', 'through-hole', 'tap-drill-hole', 'pin-hole'}:
        raise ValueError(f'unsupported hole: {name}')
    shape = plate - cutter
    require(shape.is_valid and len(shape.solids()) == 1, 'hole must leave one connected valid plate')
    return shape, p
