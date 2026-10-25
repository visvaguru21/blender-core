"""Dimensioned illustrative raised features; no mechanical performance claims."""
import math
from build123d import Align, Box, Cone, Cylinder, Pos, Rot

PROTRUSION_VARIANTS = {'draft-' + name for name in (
    'ledge', 'peg', 'stud', 'tongue', 'locating-pin', 'poka-yoke-key', 'stiffener',
    'bracket', 'cleat', 'mounting-ear', 'fin', 'ridge', 'hub', 'spoke', 'upstand')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def block(width, depth, height, x=0, y=0, z=0):
    return Pos(x, y, z) * Box(width, depth, height, align=(Align.CENTER, Align.CENTER, Align.MIN))


def cylinder(radius, height, z=0, x=0, y=0):
    return Pos(x, y, z) * Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN))


def build_additional_protrusion(entry, p):
    require(all(math.isfinite(v) and v > 0 for v in p.values()), 'dimensions must be positive and finite')
    name = entry['variant'].removeprefix('draft-')
    if name == 'ledge':
        width, wall, height = p['wall width'], p['wall thickness'], p['wall height']
        reach, thick, level = p['projection'], p['ledge thickness'], p['ledge elevation']
        require(level + thick < height, 'ledge must lie within wall height')
        shape = block(width, wall, height) + block(width, reach, thick, y=-(wall + reach) / 2, z=level)
    elif name == 'bracket':
        width, depth, thick, height = p['width'], p['foot depth'], p['thickness'], p['upright height']
        require(thick < min(width, depth, height), 'bracket thickness must leave an L profile')
        shape = block(width, depth, thick) + block(width, thick, height, y=(depth - thick) / 2, z=thick)
    elif name in {'hub', 'spoke'}:
        rim_r, inner_r = p['rim diameter'] / 2, p['rim inner diameter'] / 2
        hub_r, bore_r, thick, hub_height = p['hub diameter'] / 2, p['bore diameter'] / 2, p['rim thickness'], p['hub height']
        count, span = p['spoke count'], p['spoke width']
        require(count.is_integer() and count >= 3 and bore_r < hub_r < inner_r < rim_r,
                'wheel needs ordered radii and an integer spoke count >= 3')
        require(hub_height >= thick and span < min(2 * hub_r, inner_r - hub_r),
                'spokes must remain separated and hub cannot be thinner than rim')
        require(2 * math.asin(span / (2 * hub_r)) < 2 * math.pi / count,
                'spoke width and count must leave gaps outside the hub')
        shape = cylinder(rim_r, thick) - cylinder(inner_r, thick)
        shape += cylinder(hub_r, hub_height)
        # Spokes overlap the hub and ring by one width. The union trims the
        # overlaps; bore is cut last so the radial bars never close it.
        for index in range(int(count)):
            reach = inner_r + span / 2
            require(math.hypot(reach, span / 2) < rim_r, 'spoke end must fit within the outer rim')
            shape += Rot(0, 0, index * 360 / count) * block(reach, span, thick, x=reach / 2)
        shape -= cylinder(bore_r, hub_height)
    else:
        width, depth, thick = p['base width'], p['base depth'], p['base thickness']
        base = block(width, depth, thick)
        if name in {'peg', 'stud', 'locating-pin'}:
            radius, height = p['pin diameter'] / 2, p['pin height']
            require(2 * radius < min(width, depth), 'pin must fit on base')
            feature = cylinder(radius, height, z=thick)
            if name == 'locating-pin':
                tip, lead = p['tip diameter'] / 2, p['lead height']
                require(tip < radius and lead < height, 'lead-in must narrow the pin tip')
                feature = cylinder(radius, height - lead, z=thick)
                feature += Pos(0, 0, thick + height - lead) * Cone(radius, tip, lead, align=(Align.CENTER, Align.CENTER, Align.MIN))
        elif name == 'tongue':
            reach, span, height = p['projection'], p['tongue width'], p['tongue thickness']
            require(span < depth and height < thick, 'tongue must fit within the side face')
            feature = block(reach, span, height, x=(width + reach) / 2, z=(thick - height) / 2)
        elif name == 'poka-yoke-key':
            length, span, arm, height = p['key length'], p['key width'], p['arm thickness'], p['key height']
            require(arm < min(length, span) and length < width and span < depth, 'asymmetric L key must fit on base')
            feature = block(length, arm, height, y=-(span - arm) / 2, z=thick)
            feature += block(arm, span, height, x=-(length - arm) / 2, z=thick)
        elif name in {'stiffener', 'cleat', 'fin', 'upstand'}:
            length, span, height = p['feature length'], p['feature width'], p['feature height']
            require(length <= width and span < depth, 'raised strip must fit on base')
            y = (depth - span) / 2 if name == 'upstand' else 0
            feature = block(length, span, height, y=y, z=thick)
        elif name == 'mounting-ear':
            reach, span, diameter = p['projection'], p['ear width'], p['hole diameter']
            require(diameter < min(reach, span) and span < depth, 'mounting hole must leave a ligament')
            feature = block(reach, span, thick, x=(width + reach) / 2)
            shape = base + feature
            shape -= cylinder(diameter / 2, thick + 2, z=-1, x=(width + reach) / 2)
            require(shape.is_valid and len(shape.solids()) == 1, 'ear must remain joined to its base')
            return shape, p
        elif name == 'ridge':
            length, radius = p['ridge length'], p['ridge radius']
            require(length < width and radius < min(depth / 2, thick), 'round ridge must fit inside base')
            feature = Pos(0, 0, thick) * Rot(0, 90, 0) * Cylinder(radius, length)
        else:
            raise ValueError(f'unsupported protrusion: {name}')
        shape = base + feature
    require(shape.is_valid and len(shape.solids()) == 1, 'raised feature must form one connected valid solid')
    return shape, p
