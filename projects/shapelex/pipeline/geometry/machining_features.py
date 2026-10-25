"""Dimensioned nominal machining examples; no cutting process is simulated."""
import math

from build123d import Axis, chamfer, Align, Box, Circle, Cone, Cylinder, Pos, Polygon, Rectangle, RectangleRounded, Rot, Torus, extrude


MACHINING_NAMES = {
    'faced-surface', 'turned-diameter', 'turned-groove', 'turned-taper',
    'wrench-flats', 'milled-step', 'milled-slot', 'contour', 'parting-cutoff',
    'deburr', 'burr', 'tool-radius-corner', 'reamed-bore', 'honed-bore',
    'cross-drilled-hole', 'boring', 'face-mill-pattern', 'pocket-milled',
    'engraved-text-milled', 'chamfer-mill-edge', 'boss-machined',
    'knurled-surface-turned',
}
MACHINING_VARIANTS = {'draft-' + name for name in MACHINING_NAMES}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def block(x, y, z, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Box(x, y, z, align=ZMIN)


def cylinder(diameter, height, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Cylinder(diameter / 2, height, align=ZMIN)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_machining_feature(entry, p):
    name = entry['variant'].removeprefix('draft-')
    if name not in MACHINING_NAMES:
        raise ValueError(f'unsupported machining example: {name}')
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('machining dimensions must be positive and finite')
    w, d, t = p.get('stock width', 60), p.get('stock depth', 40), p.get('stock thickness', 12)
    size = p.get('feature size', 12)
    depth = min(p.get('feature depth', 3), t * .8)
    diameter = p.get('diameter', p.get('hole diameter', size))
    stock = block(w, d, t)
    meta = {**p, 'example': 'nominal machined shape only; toolpath, tolerance and material removal process not simulated'}

    if name == 'turned-diameter':
        return cylinder(diameter, p.get('part length', 40)), meta
    if name in {'turned-groove', 'knurled-surface-turned'}:
        length = p.get('part length', 40)
        outer = cylinder(diameter, length)
        groove_w = p.get('groove width', 2)
        groove_d = p.get('groove depth', 1)
        count = int(p.get('feature count', 3 if name == 'knurled-surface-turned' else 1))
        require(diameter > 2 * groove_d and count >= 1, 'turned grooves must leave a positive shaft core')
        for index in range(count):
            z = (index - (count - 1) / 2) * p.get('feature pitch', 6)
            cutter = Pos(0, 0, length/2 + z) * (Cylinder(diameter/2 + 1, groove_w, align=ZMIN) - Cylinder(diameter/2 - groove_d, groove_w + 2, align=ZMIN))
            outer -= cutter
        return outer, {**meta, 'groove count': count}
    if name == 'turned-taper':
        small = p.get('small diameter', diameter * .65)
        return Cone(diameter/2, small/2, p.get('part length', 40), align=ZMIN), meta
    if name == 'wrench-flats':
        shaft = cylinder(diameter, p.get('part length', 30))
        across = p.get('across flats', diameter * .78)
        require(0 < across < diameter, 'wrench flats must reduce the stock diameter')
        for angle in (0, 90, 180, 270):
            cutter = Rot(0, 0, angle) * block(diameter, diameter*2, p.get('flat length', 12), px=across/2+diameter/2, pz=p.get('flat start', 9))
            shaft -= cutter
        return shaft, {**meta, 'across flats': across}
    if name in {'milled-step', 'chamfer-mill-edge'}:
        cut_w = min(size, w * .35)
        cutter = Pos(w/2-cut_w/2, 0, t-depth) * block(cut_w+1, d+2, depth+1)
        result = stock - cutter
        if name == 'chamfer-mill-edge':
            wedge = Pos(w/2-cut_w, 0, t-depth) * extrude(Polygon((0,0),(cut_w,0),(cut_w,depth),align=None), amount=d)
            result -= wedge
        return result, meta
    if name in {'milled-slot', 'parting-cutoff', 'engraved-text-milled'}:
        if name == 'milled-slot':
            profile = RectangleRounded(size, p.get('slot width', max(2.0, size/4)), min(size/8, 1.0))
            cut = Pos(0, 0, t-depth) * extrude(profile, amount=depth+1)
            return stock - cut, meta
        if name == 'parting-cutoff':
            slot = Pos(0, 0, t-depth) * block(size/3, d+2, depth+1)
            return stock - slot, {**meta, 'cutoff kerf': size/3}
        grooves = None
        for index, y in enumerate((-size/4, 0, size/4)):
            stroke = Pos(0, y, t-depth) * block(size, max(.5, size/16), depth+1)
            grooves = stroke if grooves is None else grooves + stroke
        return stock - grooves, {**meta, 'engraved strokes': 3}
    if name == 'contour':
        radius = p.get('radius', 8)
        profile = Circle(radius)
        cut = Pos(0, 0, t-depth) * extrude(profile, amount=depth+1)
        return stock - cut, {**meta, 'contour radius': radius}
    if name == 'faced-surface':
        step = p.get('facing depth', 1.2)
        lower = block(w, d, t-step)
        upper = Pos(0, 0, t-step) * block(w*.75, d*.75, step)
        return lower + upper, {**meta, 'facing depth': step}
    if name in {'reamed-bore', 'honed-bore', 'boring'}:
        bore = diameter
        require(bore < min(w, d), 'bore must leave material around the stock')
        result = stock - cylinder(bore, t+2, pz=-1)
        if name == 'honed-bore':
            mark = Pos(bore/2, 0, 0) * cylinder(1, t*.45, pz=t*.25)
            result += mark
        return result, {**meta, 'bore diameter': bore, 'bore process example': name}
    if name == 'cross-drilled-hole':
        vertical = cylinder(diameter, t+2, pz=-1)
        transverse = Pos(0, d/2+1, t/2) * Rot(90, 0, 0) * Cylinder(diameter/2, d+2, align=ZMIN)
        return stock - vertical - transverse, {**meta, 'intersecting bore count': 2}
    if name == 'face-mill-pattern':
        pitch = p.get('feature pitch', 10)
        tool = p.get('tool diameter', size/2)
        result = stock
        for x in (-pitch, 0, pitch):
            for y in (-pitch/2, pitch/2):
                result -= Pos(x, y, t-depth) * cylinder(tool, depth+1)
        return result, {**meta, 'face-mill path sample count': 6}
    if name == 'pocket-milled':
        profile = RectangleRounded(size, size*.7, min(size/10, 1.2))
        pocket = Pos(0, 0, t-depth) * extrude(profile, amount=depth+1)
        return stock - pocket, meta
    if name in {'deburr', 'burr', 'tool-radius-corner'}:
        corner = p.get('corner radius', 3)
        if name == 'burr':
            bead = Pos(w/2, d/6, t) * Rot(90, 0, 0) * Cylinder(max(.5, depth/2), d/3, align=ZMIN)
            return stock + bead, {**meta, 'raised burr height': depth/2}
        if name == 'tool-radius-corner':
            rounded = RectangleRounded(w, d, min(corner, d/3))
            return extrude(rounded, amount=t), {**meta, 'corner radius': min(corner,d/3)}
        edge_break = p.get('edge break size', depth)
        require(edge_break < min(w, t), 'edge break must leave positive stock width and thickness')
        edge = max(stock.edges().filter_by(Axis.Y), key=lambda edge: (edge.center().Z, edge.center().X))
        return chamfer(edge, length=edge_break), {**meta, 'edge break size': edge_break}
    if name == 'boss-machined':
        boss = Pos(0, 0, t) * cylinder(size, p.get('boss height', depth*2))
        return stock + boss, meta
    raise ValueError(f'no machining example builder for {name}')
