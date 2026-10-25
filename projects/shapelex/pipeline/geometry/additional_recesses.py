"""Illustrative grooves, edge cuts, closed cavities and uniform-wall core-outs."""
import math
from build123d import Align, Box, Circle, Cylinder, Plane, Polygon, Pos, Rectangle, RectangleRounded, Rot, Sphere, extrude

RECESS_VARIANTS = {'draft-' + name for name in (
    'u-groove', 'channel', 'dado', 'rabbet', 'undercut', 'relief-groove', 'neck',
    'gasket-groove', 'spline-groove-woodwork', 'dimple', 'finger-scoop', 'thumb-notch',
    'cavity', 'core-out', 'reveal', 'flute', 'chase', 'label-recess-recesses',
    'lead-in-groove', 'oil-groove', 'drainage-groove')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def block(length, width, height, x=0, y=0, z=0):
    return Pos(x, y, z) * Box(length, width, height, align=(Align.CENTER, Align.CENTER, Align.MIN))


def build_additional_recess(entry, p):
    require(all(math.isfinite(v) and v > 0 for v in p.values()), 'dimensions must be positive and finite')
    name = entry['variant'].removeprefix('draft-')
    if name in {'relief-groove', 'neck'}:
        radius, inner, length, level, span = p['shaft diameter'] / 2, p['root diameter'] / 2, p['shaft length'], p['groove start'], p['groove width']
        require(inner < radius and level + span < length, 'shaft groove must fit within the shaft')
        outer = Cylinder(radius, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        annulus = Circle(radius + 1) - Circle(inner)
        return outer - Pos(0, 0, level) * extrude(annulus, amount=span), p

    length, width, thick = p['plate length'], p['plate width'], p['plate thickness']
    stock = block(length, width, thick)
    if name in {'u-groove', 'flute'}:
        radius = p['groove radius']
        require(2 * radius < width and radius < thick, 'half-round groove must retain floor and side ligaments')
        cutter = Pos(0, 0, thick) * Rot(0, 90, 0) * Cylinder(radius, length + 2)
    elif name in {'channel', 'dado', 'chase', 'reveal'}:
        span, depth = p['groove width'], p['groove depth']
        require(span < min(length, width) and depth < thick, 'open groove must leave a floor and adjacent faces')
        cutter = block(span, width + 2, depth + 1, z=thick - depth) if name == 'dado' else block(length + 2, span, depth + 1, z=thick - depth)
    elif name == 'rabbet':
        reach, depth = p['rabbet width'], p['rabbet depth']
        require(reach < width and depth < thick, 'rabbet must retain an upper face and floor')
        cutter = block(length + 2, reach + 1, depth + 1, y=-width / 2 + (reach - 1) / 2, z=thick - depth)
    elif name == 'undercut':
        mouth, root, depth, roof = p['mouth width'], p['root width'], p['total depth'], p['roof thickness']
        require(mouth < root < width and roof < depth < thick, 'undercut must have a narrow opening, roof and floor')
        cutter = block(length + 2, root, depth - roof, z=thick - depth)
        cutter += block(length + 2, mouth, roof + 1, z=thick - roof)
    elif name == 'gasket-groove':
        l, w, r, span, depth = p['centerline length'], p['centerline width'], p['corner radius'], p['groove width'], p['groove depth']
        require(span / 2 < r < min(l,w) / 2 and l + span < length and w + span < width and depth < thick,
                'rounded gasket path must fit inside the stock and leave a floor')
        outer = RectangleRounded(l + span, w + span, r + span / 2)
        inner = RectangleRounded(l - span, w - span, r - span / 2)
        cutter = Pos(0,0,thick - depth) * extrude(outer - inner, amount=depth + 1)
    elif name == 'spline-groove-woodwork':
        reach, span, level = p['groove depth'], p['groove height'], p['groove elevation']
        require(reach < width and level + span < thick, 'spline groove must retain upper and lower lips')
        cutter = block(length + 2, reach + 1, span, y=-width / 2 + (reach - 1) / 2, z=level)
    elif name == 'dimple':
        radius, depth = p['sphere radius'], p['dimple depth']
        require(depth < min(radius, thick) and 2 * math.sqrt(2 * radius * depth - depth**2) < min(length,width),
                'spherical dimple must fit and leave a floor')
        # The common export stage removes only zero-area tessellation facets
        # at the sphere pole, then independently reloads the closed final STL.
        cutter = Pos(0,0,thick + radius - depth) * Sphere(radius)
    elif name == 'finger-scoop':
        radius = p['scoop radius']
        require(radius < min(length / 2, width, thick), 'finger scoop must leave the opposite wall and a floor')
        cutter = Pos(0,-width / 2,thick) * Rot(-45,0,0) * Sphere(radius)
    elif name == 'thumb-notch':
        radius = p['notch radius']
        require(radius < min(length / 2, width), 'thumb notch must retain adjacent material')
        cutter = Pos(0,-width / 2,-1) * Cylinder(radius, thick + 2, align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name == 'cavity':
        l, w, h, floor = p['cavity length'], p['cavity width'], p['cavity height'], p['floor thickness']
        require(l < length and w < width and floor + h < thick, 'enclosed cavity must retain all six walls')
        cutter = block(l,w,h,z=floor)
    elif name == 'core-out':
        wall = p['wall thickness']
        require(2 * wall < min(length,width) and wall < thick, 'core-out must retain equal side walls and bottom')
        cutter = block(length - 2 * wall, width - 2 * wall, thick - wall + 1, z=wall)
    elif name == 'label-recess-recesses':
        l, w, r, depth = p['label length'], p['label width'], p['corner radius'], p['recess depth']
        require(l < length and w < width and r < min(l,w) / 2 and depth < thick,
                'label recess must fit inside the stock')
        cutter = Pos(0,0,thick - depth) * extrude(RectangleRounded(l,w,r), amount=depth + 1)
    elif name == 'lead-in-groove':
        mouth, end, reach, depth = p['mouth width'], p['end width'], p['groove length'], p['groove depth']
        require(end < mouth < length and reach < width and depth < thick, 'lead-in must narrow and retain a floor')
        profile = Polygon((-mouth/2,-width/2), (mouth/2,-width/2),
                          (end/2,-width/2 + reach), (-end/2,-width/2 + reach), align=None)
        cutter = Pos(0,0,thick - depth) * extrude(profile, amount=depth + 1)
    elif name == 'oil-groove':
        span, depth = p['groove width'], p['groove depth']
        require(span < min(length,width) and depth < thick, 'oil channels must leave a floor')
        cutter = block(length + 2, span, depth + 1, z=thick - depth)
        cutter += block(span, width + 2, depth + 1, z=thick - depth)
    elif name == 'drainage-groove':
        span, depth = p['groove width'], p['groove depth']
        require(span < width and depth < thick, 'V drainage channel must retain side faces and floor')
        triangle = Plane.YZ * Polygon((-span/2,thick), (span/2,thick), (0,thick - depth), align=None)
        cutter = Pos(-length/2,0,0) * extrude(triangle, amount=length, dir=(1,0,0))
    else:
        raise ValueError(f'unsupported recess: {name}')
    shape = stock - cutter
    require(shape.is_valid and len(shape.solids()) == 1, 'recess must leave one connected valid solid')
    return shape, p
