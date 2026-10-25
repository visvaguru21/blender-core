"""Dimension-bound enclosure details and illustrative housing parts.

The examples describe nominal sample geometry only. No ingress protection,
impact strength, snap force, sealing, or printer fit is implied.
"""
import math

from build123d import Align, Box, Circle, Compound, Cylinder, Pos, Polygon, Rectangle, RectangleRounded, Rot, extrude


ENCLOSURE_NAMES = {
    'split-line', 'reveal-line', 'top-shell', 'bottom-shell', 'screw-cover',
    'battery-compartment', 'battery-door', 'button-cutout', 'button-cap',
    'cantilever-button', 'light-pipe', 'led-window', 'display-window',
    'port-cutout-enclosure-features', 'cable-gland', 'strain-relief', 'grommet',
    'vent-grille', 'speaker-grille', 'rubber-foot', 'foot-recess',
    'wall-mount-keyhole', 'din-rail-clip', 'label-recess-enclosure-features',
    'nameplate', 'gasket-groove-enclosure', 'snap-fit-lid', 'sliding-lid',
    'hinged-lid', 'friction-fit-lid', 'soft-touch-zone', 'grip-zone', 'thumb-rest',
    'drop-protection-corner', 'pull-tab', 'lanyard-hole', 'hanging-hole',
    'mounting-flange-enclosure', 'pcb-standoff', 'pcb-guide-rail',
    'chamfered-reveal', 'parting-line-step', 'window-ledge', 'cover-lens',
    'break-line',
}
ENCLOSURE_VARIANTS = {'draft-' + name for name in ENCLOSURE_NAMES if name != 'break-line'} | {'draft-draft-break-line'}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def block(width, depth, height, x=0, y=0, z=0):
    return Pos(x, y, z) * Box(width, depth, height, align=ZMIN)


def cylinder(diameter, height, x=0, y=0, z=0):
    return Pos(x, y, z) * Cylinder(diameter / 2, height, align=ZMIN)


def build_enclosure_feature(entry, p):
    name = 'break-line' if entry['id'] == 'draft-break-line' else entry['variant'].removeprefix('draft-')
    require(name in ENCLOSURE_NAMES, f'unsupported enclosure feature: {name}')
    require(all(math.isfinite(v) and v > 0 for v in p.values()), 'dimensions must be positive and finite')
    w, d, t = p['panel width'], p['panel depth'], p['panel thickness']
    fw, fh, fd = p['feature width'], p['feature height'], p['feature depth']
    require(fw < w and fh < d and t < min(w, d) / 4, 'feature and panel dimensions must retain surrounding material')
    panel = block(w, d, t)
    hole_d = p.get('hole diameter', min(fw, fh) * .45)
    pitch = p.get('feature pitch', max(hole_d * 1.8, 8.0))
    count = int(p.get('feature count', 4))
    meta = {**p, 'example': 'illustrative nominal enclosure geometry; seal, impact, snap force and process performance unverified'}

    if name in {'split-line', 'reveal-line', 'parting-line-step', 'chamfered-reveal', 'break-line'}:
        groove = min(fd, t * .45)
        width = min(fw, w * .85)
        shape = panel - Pos(0, 0, t - groove) * block(width, min(1.2, fh), groove + 1)
        if name in {'parting-line-step', 'chamfered-reveal'}:
            seam_width=min(1.2,fh)
            shape += block(width,seam_width*.6,groove+.05,y=seam_width,z=t-.05)
        return shape, {**meta, 'seam width': min(1.2, fh), 'seam depth': groove}

    if name in {'top-shell', 'bottom-shell', 'battery-compartment'}:
        height = max(fh, 18.0)
        wall = p.get('wall thickness', 2.0)
        require(2 * wall < min(w, d) and wall < height / 3, 'shell wall must leave a usable cavity')
        shell = block(w, d, height)
        cavity_z = wall
        cavity_height = height - wall + 1 if name == 'bottom-shell' else height - 2 * wall
        cavity = Pos(0, 0, cavity_z) * block(w - 2 * wall, d - 2 * wall, cavity_height)
        shell -= cavity
        if name == 'top-shell':
            shell = Rot(180, 0, 0) * shell
        return shell, {**meta, 'housing height': height, 'wall thickness': wall, 'cavity width': w - 2 * wall, 'cavity depth': d - 2 * wall}

    if name in {'screw-cover', 'battery-door', 'nameplate', 'mounting-flange-enclosure'}:
        plate_t = max(1.5, min(t, fd))
        shape = block(w, d, plate_t)
        if name == 'nameplate':
            shape += Pos(0, 0, plate_t) * block(fw, fh, min(fd, 1.0))
        if name in {'screw-cover', 'mounting-flange-enclosure'}:
            offset_x, offset_y = w / 2 - pitch / 2, d / 2 - pitch / 2
            for x in (-offset_x, offset_x):
                for y in (-offset_y, offset_y):
                    shape -= Pos(x, y, -1) * cylinder(hole_d, plate_t + 2)
        if name == 'battery-door':
            shape += Pos(0, -d * .38, plate_t) * block(fw, max(1.5, fh / 5), min(fd, 1.2))
        return shape, meta

    if name in {'button-cutout', 'foot-recess', 'label-recess-enclosure-features', 'display-window', 'led-window', 'port-cutout-enclosure-features'}:
        depth = min(fd, t * .7)
        if name in {'display-window', 'label-recess-enclosure-features'}:
            profile = RectangleRounded(fw, fh, min(fw, fh) * .08)
            cut = Pos(0, 0, t - depth) * extrude(profile, amount=depth + 1)
        elif name == 'port-cutout-enclosure-features':
            cut = None
            for index in range(3):
                x = (index - 1) * pitch
                hole = Pos(x, 0, -1) * cylinder(hole_d, t + 2)
                cut = hole if cut is None else cut + hole
        elif name == 'foot-recess':
            cut = Pos(0, 0, t - depth) * cylinder(hole_d * 2, depth + 1)
        else:
            cut = Pos(0, 0, t - depth) * cylinder(hole_d, depth + 1)
        shape = panel - cut
        return shape, {**meta, 'recess depth': depth}

    if name in {'vent-grille', 'speaker-grille'}:
        rows = 4 if name == 'vent-grille' else 5
        cols = 6 if name == 'vent-grille' else 5
        hole = min(hole_d, pitch * .45)
        require((cols - 1) * pitch + hole < w and (rows - 1) * pitch + hole < d,
                'grille openings must fit within the panel')
        shape = panel
        for row in range(rows):
            for col in range(cols):
                x = (col - (cols - 1) / 2) * pitch
                y = (row - (rows - 1) / 2) * pitch
                if name == 'vent-grille':
                    cut = Pos(x, y, -1) * cylinder(hole, t + 2)
                else:
                    slot = RectangleRounded(hole * 2.5, hole, hole * .49)
                    cut = Pos(x, y, -1) * extrude(slot, amount=t + 2)
                shape -= cut
        return shape, {**meta, 'opening count': rows * cols, 'opening pitch': pitch}

    if name in {'wall-mount-keyhole', 'lanyard-hole', 'hanging-hole', 'grommet'}:
        hole = hole_d if name != 'wall-mount-keyhole' else max(hole_d * 1.8, fw * .55)
        shape = panel - Pos(0, 0, -1) * cylinder(hole, t + 2)
        if name == 'wall-mount-keyhole':
            neck = Rectangle(hole * .42, fh * .55)
            shape -= Pos(0, fh * .3, -1) * extrude(neck, amount=t + 2)
        if name == 'grommet':
            ring = cylinder(fw, fh) - cylinder(hole, fh + 2, z=-1)
            shape=panel-cylinder(fw+.2,t+2,z=-1)
            return Compound(children=[shape, Pos(0, 0, t - fh / 2) * ring]),{**meta,'clearance convention':'0.1 mm radial display gap'}
        return shape, meta

    if name in {'button-cap', 'cantilever-button', 'light-pipe', 'cover-lens', 'window-ledge', 'pull-tab', 'soft-touch-zone', 'grip-zone', 'thumb-rest', 'drop-protection-corner'}:
        if name == 'light-pipe':
            shaft = cylinder(hole_d * .7, fh, z=t)
            cap = Pos(0, 0, t + fh) * cylinder(fw, min(fd, 1.5))
            return panel + shaft + cap, {**meta, 'light-pipe shaft diameter': hole_d * .7}
        if name == 'cover-lens':
            lens = Pos(0, 0, t) * extrude(RectangleRounded(fw, fh, min(fw, fh) * .2), amount=fd)
            return Compound(children=[panel, lens]), {**meta, 'assembly state': 'lens seated on panel; optical properties not modeled'}
        if name == 'window-ledge':
            frame = block(fw, fh, fd) - Pos(0, 0, -1) * block(fw * .68, fh * .68, fd + 2)
            return panel + Pos(0, 0, t) * frame, meta
        if name == 'pull-tab':
            tab = Pos(0, d / 2 + fh *.35, t-fd*.5) * block(fw, fh, fd)
            hole = Pos(0, d / 2 + fh *.35, t-fd-1) * cylinder(hole_d, fd*2 + 2)
            return panel + (tab - hole), meta
        if name == 'drop-protection-corner':
            bumper = Pos(w / 2 - fw / 2, d / 2 - fh / 2, t) * block(fw, fh, fd)
            bumper += Pos(-w / 2 + fw / 2, d / 2 - fh / 2, t) * block(fw, fh, fd)
            bumper += Pos(w / 2 - fw / 2, -d / 2 + fh / 2, t) * block(fw, fh, fd)
            bumper += Pos(-w / 2 + fw / 2, -d / 2 + fh / 2, t) * block(fw, fh, fd)
            return panel + bumper, meta
        if name == 'cantilever-button':
            beam = Pos(0, -d / 2 + fh / 2, t) * block(fw, fh, max(1.0, fd / 2))
            button = Pos(0, -d / 2 + fh / 2, t + fd / 2) * cylinder(hole_d, fd / 2)
            return panel + beam + button, meta
        if name == 'thumb-rest':
            dome = Pos(0, 0, t) * extrude(RectangleRounded(fw, fh, min(fw, fh) * .45), amount=fd)
            return panel + dome, meta
        zones = []
        count_zones = max(2, min(8, count))
        for index in range(count_zones):
            x = (index - (count_zones - 1) / 2) * min(pitch, fw / count_zones)
            zones.append(Pos(x, 0, t) * block(fw / count_zones * .7, fh, fd))
        shape = panel
        for zone in zones:
            shape += zone
        return shape, {**meta, 'grip segment count': count_zones}

    if name in {'cable-gland', 'strain-relief'}:
        bore = hole_d
        require(bore < fw, 'cable opening must remain inside the gland')
        gland = cylinder(fw, fh) - cylinder(bore, fh + 2, z=-1)
        if name == 'strain-relief':
            for index in range(4):
                z = fh * (.25 + index * .17)
                gland += Pos(0, 0, z) * (cylinder(fw * 1.15, max(.5, fd / 3)) - cylinder(bore, fd, z=-.25))
        return gland, {**meta, 'cable opening diameter': bore}

    if name in {'rubber-foot', 'pcb-standoff'}:
        outer = cylinder(fw, fh)
        if name == 'pcb-standoff':
            flange = cylinder(fw * 1.35, max(1.0, fd))
            outer += flange
            outer -= cylinder(hole_d, fh + 2, z=-1)
        return outer, meta

    if name == 'pcb-guide-rail':
        rail = block(w * .8, fd, fh)
        rail += Pos(0, fd / 2, fh * .7) * block(w * .8, fd / 2, fh * .3)
        return rail, meta

    if name == 'din-rail-clip':
        half = w * .325
        profile = Polygon((-half, 0), (half, 0), (half, -t), (half*.55, -t),
                          (half*.55, -fh+t), (-half*.55, -fh+t), (-half*.55, -t), (-half, -t), align=None)
        return extrude(profile, amount=d), {**meta, 'profile length': d}

    if name == 'gasket-groove-enclosure':
        groove_w = min(fd, t * .6)
        outer = block(w * .8, d * .8, groove_w)
        inner = block(w * .8 - 2 * pitch, d * .8 - 2 * pitch, groove_w + 1)
        channel = outer - inner
        return panel - Pos(0, 0, t - groove_w) * channel, {**meta, 'groove width': pitch, 'groove depth': groove_w}

    if name in {'snap-fit-lid', 'sliding-lid', 'hinged-lid', 'friction-fit-lid'}:
        wall = p.get('wall thickness', 2.0)
        clearance = p.get('fit clearance', .25)
        height = max(fh, 16.0)
        base = block(w, d, height) - Pos(0, 0, wall) * block(w - 2 * wall, d - 2 * wall, height)
        lid_t = max(1.5, t)
        lid = Pos(0, 0, height + clearance) * block(w, d, lid_t)
        skirt = Pos(0, 0, height + clearance - fh / 3) * (block(w - 2 * wall, d - 2 * wall, fh / 3) - block(w - 4 * wall, d - 4 * wall, fh / 3 + 1))
        lid += skirt
        if name == 'snap-fit-lid':
            for x in (-w * .35, w * .35):
                lid += Pos(x, 0, height + clearance - 1) * block(max(1.0, wall / 2), fh / 3, fh / 2)
        if name == 'sliding-lid':
            for y in (-d / 2 + wall, d / 2 - wall):
                lid += Pos(0, y, height + clearance - 1) * block(w * .8, wall / 2, fh / 4)
        if name == 'hinged-lid':
            for x in (-fw / 3, fw / 3):
                lid += Pos(x, d / 2, height + clearance + lid_t / 2) * Rot(90, 0, 0) * Cylinder(wall, fw / 3, align=ZMIN)
        return Compound(children=[base, Pos(0,0,fh+wall)*lid]), {**meta, 'wall thickness': wall, 'fit clearance': clearance, 'assembly state': 'lid exploded above housing; motion and insertion fit not modeled'}

    raise ValueError(f'no enclosure builder for {name}')
