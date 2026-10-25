"""Dimensioned illustrative section stock; no commercial size certification."""
from __future__ import annotations

import math
from build123d import Box, Circle, Cylinder, Ellipse, Polygon, Pos, Rot, extrude

SECTION_VARIANTS = {
    'draft-' + name for name in (
        'equal-angle', 'unequal-angle', 'h-section', 'c-section', 'u-section',
        'lipped-channel', 'z-section', 'hat-section', 'rectangular-hollow-section',
        'square-hollow-section', 'circular-hollow-section', 'oval-tube', 'round-bar',
        'square-bar', 'flat-bar', 'hexagonal-bar', 'half-round-bar', 'bulb-flat',
        't-slot-extrusion-profile', 'v-slot-extrusion-profile', 'strut-channel',
        'sigma-section', 'rail-section', 'corrugated-profile',
    )
}


def build_section(entry, p):
    name = entry['variant'].removeprefix('draft-')
    if entry['variant'] not in SECTION_VARIANTS:
        raise ValueError(f"Unknown section: {name}")
    if any(not math.isfinite(value) or value <= 0 for value in p.values()):
        raise ValueError(f"{entry['id']}: section dimensions must be finite and positive")
    length = p['length']

    def block(width, height, x=0, y=0):
        return Pos(x, y, 0) * Box(width, height, length)

    def profile(points):
        return Pos(0, 0, -length / 2) * extrude(Polygon(*points, align=None), amount=length)

    def require(condition, reason):
        if not condition:
            raise ValueError(f"{entry['id']}: {reason}")

    if name in {'round-bar', 'circular-hollow-section', 'half-round-bar'}:
        diameter = p.get('diameter', p.get('outer diameter'))
        shape = Cylinder(diameter / 2, length)
        if name == 'circular-hollow-section':
            require(p['inner diameter'] < diameter, 'bore must be smaller than outside diameter')
            shape -= Cylinder(p['inner diameter'] / 2, length + 2)
        elif name == 'half-round-bar':
            shape &= block(diameter + 2, diameter / 2, y=diameter / 4)
        return shape, p
    if name in {'square-bar', 'flat-bar'}:
        return block(p['width'], p['height']), p
    if name == 'hexagonal-bar':
        radius = p['across flats'] / math.sqrt(3)
        return profile([(radius * math.cos(i * math.pi / 3), radius * math.sin(i * math.pi / 3)) for i in range(6)]), p
    if name in {'rectangular-hollow-section', 'square-hollow-section', 'oval-tube'}:
        width, height, wall = p['width'], p['height'], p['wall thickness']
        require(2 * wall < min(width, height), 'wall must leave a positive opening')
        if name == 'square-hollow-section':
            require(width == height, 'square section needs equal width and height')
        if name == 'oval-tube':
            # Wall thickness is the semi-axis difference. It does not claim
            # a constant normal offset of an ellipse.
            sketch = Ellipse(width / 2, height / 2) - Ellipse(width / 2 - wall, height / 2 - wall)
            return Pos(0, 0, -length / 2) * extrude(sketch, amount=length), p
        return block(width, height) - block(width - 2 * wall, height - 2 * wall), p
    if name == 'bulb-flat':
        width, thickness, diameter = p['web width'], p['web thickness'], p['bulb diameter']
        require(diameter > thickness, 'bulb must be larger than web thickness')
        shape = block(width, thickness) + Pos(width / 2 - thickness / 2, 0, 0) * Cylinder(diameter / 2, length)
        return shape, p
    if name in {'t-slot-extrusion-profile', 'v-slot-extrusion-profile'}:
        size, throat, root, depth, root_height = p['width'], p['throat width'], p['root width'], p['slot depth'], p['root height']
        require(throat < root < size / 2 and root_height < depth < size / 2,
                'slots must leave a central core and have wider roots than throats')
        shape = block(size, size)
        cutter = block(depth - root_height + 1, throat, x=size / 2 - (depth - root_height) / 2 + 0.5)
        cutter += block(root_height, root, x=size / 2 - depth + root_height / 2)
        if name == 'v-slot-extrusion-profile':
            opening = p['opening width']
            mouth_depth = p['mouth depth']
            require(throat < opening < size / 2 and mouth_depth < depth - root_height,
                    'V mouth must fit above the slot root')
            cutter += profile([(size / 2 + 1, -opening / 2), (size / 2 + 1, opening / 2),
                               (size / 2, opening / 2), (size / 2 - mouth_depth, throat / 2),
                               (size / 2 - mouth_depth, -throat / 2), (size / 2, -opening / 2)])
        for angle in (0, 90, 180, 270):
            shape -= Rot(0, 0, angle) * cutter
        bore = p['bore diameter']
        require(bore < size - 2 * depth, 'bore must fit in the central core')
        return shape - Cylinder(bore / 2, length + 2), p
    if name in {'sigma-section', 'corrugated-profile'}:
        from shapely.geometry import LineString
        width, height, thickness = p['centerline width'], p['centerline height'], p['thickness']
        require(thickness < height / 3, 'fold thickness must be smaller than fold height')
        if name == 'sigma-section':
            points = [(-width / 2, height / 2), (0, height / 2), (0, height / 4),
                      (width / 2, 0), (0, -height / 4), (0, -height / 2), (-width / 2, -height / 2)]
        else:
            pitch = p['pitch']
            waves = width / pitch
            require(waves >= 1 and abs(waves - round(waves)) < 1e-8,
                    'centerline width must contain a whole number of pitches')
            require(thickness < pitch / 8, 'fold thickness must fit the pitch')
            points = []
            for i in range(round(waves)):
                x = -width / 2 + i * pitch
                points.extend([(x, -height / 2), (x + pitch / 4, -height / 2),
                               (x + pitch / 2, height / 2), (x + 3 * pitch / 4, height / 2)])
            points.append((width / 2, -height / 2))
        outline = LineString(points).buffer(thickness / 2, cap_style=2, join_style=2)
        require(outline.geom_type == 'Polygon' and not outline.interiors, 'folds must make one nonoverlapping strip')
        return profile(list(outline.exterior.coords)[:-1]), p
    width, height = p['width'], p['height']
    thickness = p.get('thickness', p.get('web thickness'))
    require(thickness < min(width, height) / 3, 'section thickness must leave the profile open')
    if name in {'equal-angle', 'unequal-angle'}:
        if name == 'equal-angle':
            require(width == height, 'equal angle needs equal legs')
        return block(width, thickness, y=-height / 2 + thickness / 2) + block(thickness, height, x=-width / 2 + thickness / 2), p
    if name == 'h-section':
        flange = p['flange thickness']
        require(2 * flange < height, 'flanges must leave positive web height')
        return (block(thickness, height) + block(width, flange, y=(height - flange) / 2)
                + block(width, flange, y=-(height - flange) / 2)), p
    if name == 'z-section':
        return (block(thickness, height) + block((width + thickness) / 2, thickness, x=-(width - thickness) / 4, y=(height - thickness) / 2)
                + block((width + thickness) / 2, thickness, x=(width - thickness) / 4, y=-(height - thickness) / 2)), p
    if name == 'rail-section':
        foot, head, head_width = p['foot thickness'], p['head thickness'], p['head width']
        require(foot + head < height and thickness < head_width <= width, 'head and foot must leave a web')
        return (block(width, foot, y=-(height - foot) / 2) + block(thickness, height)
                + block(head_width, head, y=(height - head) / 2)), p
    if name == 'hat-section':
        crown = p['crown width']
        require(2 * thickness < crown < width - 2 * thickness, 'crown must leave side webs and brims')
        shape = block(crown, thickness, y=(height - thickness) / 2)
        shape += block(thickness, height, x=(crown - thickness) / 2)
        shape += block(thickness, height, x=-(crown - thickness) / 2)
        brim = (width - crown) / 2 + thickness
        shape += block(brim, thickness, x=(width + crown - 2 * thickness) / 4, y=-(height - thickness) / 2)
        shape += block(brim, thickness, x=-(width + crown - 2 * thickness) / 4, y=-(height - thickness) / 2)
        return shape, p
    if name in {'c-section', 'u-section', 'lipped-channel', 'strut-channel'}:
        if name == 'c-section':
            return (block(thickness, height, x=-(width - thickness) / 2)
                    + block(width, thickness, y=(height - thickness) / 2)
                    + block(width, thickness, y=-(height - thickness) / 2)), p
        # U orientation, opening upward.
        shape = block(width, thickness, y=-(height - thickness) / 2)
        shape += block(thickness, height, x=-(width - thickness) / 2)
        shape += block(thickness, height, x=(width - thickness) / 2)
        if name in {'lipped-channel', 'strut-channel'}:
            lip = p['lip width']
            require(thickness < lip < width / 2, 'lips must leave an opening')
            shape += block(lip, thickness, x=-(width - lip) / 2, y=(height - thickness) / 2)
            shape += block(lip, thickness, x=(width - lip) / 2, y=(height - thickness) / 2)
        if name == 'strut-channel':
            slot_width, slot_length, pitch = p['slot width'], p['slot length'], p['slot pitch']
            require(slot_width < width - 2 * thickness and slot_width < slot_length < pitch <= length,
                    'back slots must be separate and fit the channel')
            # Round-ended slots through the back, along the stock's length.
            count = math.floor(length / pitch)
            for i in range(count):
                z = (i - (count - 1) / 2) * pitch
                cutter = Pos(0, -(height - thickness) / 2, z) * Box(slot_width, thickness + 2, slot_length - slot_width)
                for sign in (-1, 1):
                    cutter += Pos(0, -(height - thickness) / 2, z + sign * (slot_length - slot_width) / 2) * Rot(90, 0, 0) * Cylinder(slot_width / 2, thickness + 2)
                shape -= cutter
        return shape, p
    raise ValueError(f"Section builder missing: {name}")
