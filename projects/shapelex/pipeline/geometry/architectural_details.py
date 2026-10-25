"""Dimensioned architectural ornament and masonry samples."""
import math

from build123d import Align, Box, Cone, Cylinder, Pos, Polygon, Sphere, Torus, Rot, extrude


ARCHITECTURAL_DETAIL_NAMES = {
    'egg-and-dart', 'bead-and-reel', 'entablature', 'pediment', 'corbel',
    'console', 'keystone', 'voussoir', 'lintel', 'soffit', 'parapet', 'coffer',
    'niche', 'oculus', 'barrel-vault', 'groin-vault', 'dome-architectural',
    'cupola', 'quoin', 'bracket-architectural', 'finial', 'trefoil-arch',
}
ARCHITECTURAL_DETAIL_VARIANTS = {'draft-' + name for name in ARCHITECTURAL_DETAIL_NAMES}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def block(x, y, z, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Box(x, y, z, align=ZMIN)


def build_architectural_detail(entry, p):
    name = entry['variant'].removeprefix('draft-')
    if name not in ARCHITECTURAL_DETAIL_NAMES:
        raise ValueError(f'unsupported architectural detail: {name}')
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('architectural dimensions must be positive and finite')
    w = p.get('feature width', p.get('span', 40.0))
    d = p.get('feature depth', p.get('depth', 12.0))
    h = p.get('feature height', p.get('rise', 18.0))
    wall = p.get('wall thickness', 4.0)
    require = lambda condition, message: None if condition else (_ for _ in ()).throw(ValueError(message))

    if name in {'egg-and-dart', 'bead-and-reel'}:
        pitch = p.get('feature pitch', 8.0)
        count = int(p.get('feature count', 5))
        require(count >= 2 and (count - 1) * pitch < d, 'ornament repeat count and pitch must fit its rail')
        rail = block(w, d, wall)
        for index in range(count):
            y = (index - (count - 1) / 2) * pitch
            if name == 'egg-and-dart':
                egg = Pos(0, y, wall) * Sphere(min(wall, pitch) * .38)
                dart = Pos(0, y + pitch / 2, wall) * Cone(wall * .24, 0.15, wall * .8, align=ZMIN)
                rail += egg + dart
            else:
                rail += Pos(0, y, wall) * Cylinder(wall * .4, wall * 1.5, align=ZMIN)
                if index < count - 1:
                    rail += Pos(0, y + pitch / 2, wall) * Sphere(wall * .34)
        return rail, {**p, 'repeat count': count, 'ornament': name}

    if name == 'entablature':
        base = block(w, d, wall, pz=0)
        frieze = block(w, d * .82, h * .55, pz=wall)
        cornice = block(w * 1.18, d, wall, pz=wall + h * .55)
        return base + frieze + cornice, p

    if name in {'pediment', 'trefoil-arch'}:
        span, rise = p.get('span', w), p.get('rise', h)
        if name == 'pediment':
            outline = Polygon((-span/2, 0), (span/2, 0), (0, rise), align=None)
        else:
            # A three-lobed crown assembled as a continuous pointed opening profile.
            outline = Polygon((-span/2, 0), (-span/2, rise*.55), (-span*.28, rise*.82),
                              (-span*.14, rise*.55), (0, rise), (span*.14, rise*.55),
                              (span*.28, rise*.82), (span/2, rise*.55), (span/2, 0), align=None)
        shape = extrude(outline, amount=d)
        if name == 'trefoil-arch':
            opening = Pos(0, rise*.18, 0) * extrude(Polygon((-span*.35, 0), (-span*.35, rise*.38), (0, rise*.7), (span*.35, rise*.38), (span*.35, 0), align=None), amount=d + 2)
            shape -= Pos(0, 0, -1) * opening
        return shape, {**p, 'profile': name}

    if name in {'corbel', 'console', 'bracket-architectural'}:
        thickness = min(wall, d / 3)
        upright = block(w, thickness, h)
        shelf = block(w, d, thickness, py=-(d-thickness)/2, pz=h-thickness)
        gusset = Pos(0, -(d-thickness)/2, thickness) * extrude(Polygon((-w/2, 0), (w/2, 0), (w/2, h-thickness), align=None), amount=d-thickness)
        return upright + shelf + gusset, {**p, 'support type': name}

    if name in {'keystone', 'voussoir'}:
        inner = w * .65 if name == 'keystone' else w * .75
        outline = Polygon((-inner/2, 0), (inner/2, 0), (w/2, h), (-w/2, h), align=None)
        return extrude(outline, amount=d), {**p, 'masonry unit': name}

    if name == 'lintel':
        return block(w, d, h), p

    if name == 'soffit':
        panel = block(w, d, wall)
        rib_count = max(2, int(p.get('feature count', 4)))
        pitch = w / (rib_count + 1)
        for index in range(1, rib_count + 1):
            panel += block(wall / 2, d, wall, px=(index - (rib_count+1)/2) * pitch, pz=-wall)
        return panel, {**p, 'rib count': rib_count}

    if name == 'parapet':
        wall_body = block(w, wall, h)
        coping = block(w * 1.12, wall * 1.6, wall, pz=h)
        return wall_body + coping, p

    if name == 'coffer':
        depth = min(wall, h * .45)
        plate = block(w, d, wall)
        pocket = block(w * .6, d * .6, depth + 1, pz=wall-depth)
        return plate - pocket, {**p, 'recess depth': depth}

    if name == 'niche':
        body = block(w, d, h)
        opening_w, opening_h = w * .55, h * .7
        cavity = block(opening_w, d * .75, opening_h, pz=wall)
        body -= Pos(0, -d*.15, 0) * cavity
        return body, {**p, 'opening width': opening_w, 'opening height': opening_h}

    if name == 'oculus':
        radius = p.get('radius', 8.0)
        tube = p.get('wall thickness', 2.0)
        require(radius > tube, 'oculus radius must exceed its rim thickness')
        ring = Torus(radius - tube/2, tube/2)
        return ring, {**p, 'outer diameter': 2*radius, 'inner diameter': 2*(radius-tube)}

    if name in {'barrel-vault', 'groin-vault'}:
        radius = w / 2
        inner_radius = radius - wall
        require(inner_radius > 0, 'vault wall thickness must be smaller than its radius')
        points = []
        steps = 32
        for index in range(steps + 1):
            angle = math.pi - math.pi * index / steps
            points.append((radius * math.cos(angle), radius * math.sin(angle)))
        for index in range(steps + 1):
            angle = math.pi * index / steps
            points.append((inner_radius * math.cos(angle), inner_radius * math.sin(angle)))
        vault = extrude(Polygon(*points, align=None), amount=d)
        if name == 'groin-vault':
            vault += Rot(0, 0, 90) * vault
        return vault, {**p, 'outer radius': radius, 'inner radius': inner_radius}

    if name in {'dome-architectural', 'cupola'}:
        radius = w / 2
        dome = Sphere(radius)
        dome -= Pos(0, 0, -radius) * block(radius*3, radius*3, radius)
        if name == 'cupola':
            drum = Cylinder(radius*.62, h*.35, align=(Align.CENTER, Align.CENTER, Align.MIN))
            roof = Pos(0, 0, h*.35) * Cone(radius*.62, radius*.08, h*.5, align=ZMIN)
            dome = drum + roof
        return dome, {**p, 'dome radius': radius}

    if name == 'quoin':
        count = int(p.get('feature count', 4))
        require(count >= 2 and h > 0, 'quoin needs at least two courses')
        corner = None
        for index in range(count):
            course = block(w, d, h/count, px=(w*.08 if index % 2 else 0), pz=index*h/count)
            corner = course if corner is None else corner + course
        return corner, {**p, 'course count': count}

    if name == 'finial':
        base = Cylinder(w*.3, wall, align=(Align.CENTER, Align.CENTER, Align.MIN))
        stem = Pos(0, 0, wall-.1) * Cone(w*.22, w*.12, h*.45, align=ZMIN)
        bulb = Pos(0, 0, wall+h*.35) * Sphere(w*.18)
        tip = Pos(0, 0, wall+h*.65) * Cone(w*.16, .2, h*.35, align=ZMIN)
        return base + stem + bulb + tip, p

    raise ValueError(f'no architectural detail builder for {name}')
