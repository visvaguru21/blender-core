"""Bind the plan's material roles to surfaces of the measured source mesh.

Box-cut coupons classify faces on the six measured envelope planes as stock,
and the remaining faces as the cut. Raised-feature rules use the builder's
explicit base dimensions. Unclassified standalone objects remain wholly orange;
this module never moves geometry or fabricates removed-material pixels.
"""
import numpy as np

BASE, FEATURE, SECOND, FLAT = range(4)
PALETTE = ((201, 205, 210), (255, 122, 26), (124, 156, 191), (255, 227, 207))


def visible_surface_points(depth, nearest_sample, anchors, bounds, scale=2):
    """Invert the actual orthographic z-buffer at its selected subpixel.

    The points are on the STL surface, not guessed from the image's color.
    Output order matches depth[np.isfinite(depth)].
    """
    from render_passes import camera_basis
    height, width = depth.shape
    right, up, toward = camera_basis(anchors['camera']['direction'])
    ortho = anchors['camera']['orthoScaleMm']
    rows, columns = np.indices(depth.shape)
    valid = np.isfinite(depth)
    x = columns * scale + nearest_sample % scale
    y = rows * scale + nearest_sample // scale
    vx = (x[valid] / (width * scale - 1) - .5) * ortho
    vy = (.5 - y[valid] / (height * scale - 1)) * ortho * height / width
    bounds = np.asarray(bounds)
    center = bounds.mean(axis=0)
    distance = np.max(bounds[1] - bounds[0]) * 3.2
    return (center + vx[:, None] * right + vy[:, None] * up
            + (distance - depth[valid])[:, None] * toward)


def shade_surface(record, points, normals, bounds):
    """Matte technical shading using the same role palette on every plate."""
    roles, method = face_roles(record, points, bounds)
    illumination = np.full(len(points), .28, dtype=np.float32)
    for direction, weight in (((-3, -4, 5), .55), ((4, -1, 2.5), .28), ((1, 4, 3.5), .20)):
        light = np.asarray(direction, dtype=float)
        light /= np.linalg.norm(light)
        illumination += np.maximum(0, np.asarray(normals) @ light).astype(np.float32) * weight
    illumination = np.clip(illumination, .55, 1)
    illumination[roles == FLAT] = 1
    colors = np.asarray(PALETTE, dtype=float)[roles]
    return np.clip(colors * illumination[:, None], 0, 255).astype(np.uint8), roles, method


def face_roles(record, centers, bounds):
    points = np.asarray(centers, dtype=float)
    bounds = np.asarray(bounds, dtype=float)
    p, name, category = record.get('parameters', {}), record['id'], record.get('category')
    roles = np.full(len(points), FEATURE, dtype=np.uint8)
    epsilon = 1e-4
    if category in {'section', 'shape-2d'}:
        roles[:] = FLAT
        return roles, 'flat-profile'
    if name == 'internal-thread':
        radial = np.linalg.norm(points[:, :2], axis=1)
        outside = radial >= p['outer diameter'] / 2 - .03
        ends = np.isclose(points[:,2],bounds[0,2],atol=epsilon) | np.isclose(points[:,2],bounds[1,2],atol=epsilon)
        roles[outside | ends] = BASE
        return roles, 'internal-thread-wall-and-outer-sleeve'
    if name == 'elephant-foot-compensation':
        roles[:] = BASE
        first_layer_bottom = bounds[1, 2] - p['first-layer height']
        roles[points[:, 2] >= first_layer_bottom - .01] = FEATURE
        return roles, 'inset-first-layer-footprint'
    if name == 'dovetail-joint':
        roles[:] = SECOND
        roles[points[:, 0] < -.01] = BASE
        x = np.clip(points[:, 0], 0, p['tail depth'])
        tail_half_width = p['width'] / 2 + x * np.tan(np.radians(p['angle']))
        male_tail = ((points[:, 0] >= -.01) & (points[:, 0] <= p['tail depth'] + .01)
                     & (np.abs(points[:, 1]) <= tail_half_width + .03))
        roles[male_tail] = FEATURE
        return roles, 'dovetail-male-female-assembly'
    if name == 'rack-and-pinion':
        rack_stock = ((points[:, 0] >= -p['rack length']/2 - .01)
                      & (points[:, 0] <= p['rack length']/2 + .01)
                      & (points[:, 1] < p['rack root y'] - .02))
        roles[rack_stock] = BASE
        centers = ((np.arange(p['rack tooth count']) - (p['rack tooth count'] - 1) / 2)
                   * p['rack pitch'])
        tooth_distance = np.min(np.abs(points[:, 0, None] - centers[None, :]), axis=1)
        rack_teeth = ((points[:, 1] >= p['rack root y'] - .02)
                      & (points[:, 1] <= p['rack tip y'] + .02)
                      & (tooth_distance <= p['rack tooth root width']/2 + .05))
        roles[rack_teeth] = SECOND
        return roles, 'rack-and-involute-pinion-assembly'
    if category in {'solid', 'polyhedron', 'shape-2d', 'curve', 'thread-fastener'}:
        return roles, 'standalone-object'
    if name == 'back-spotface':
        roles[:] = BASE
        radial = np.linalg.norm(points[:, :2], axis=1)
        roles[(points[:, 2] <= p['spotface depth'] + epsilon)
              & (radial > p['hole diameter'] / 2 + .02)
              & (radial <= p['spotface diameter'] / 2 + epsilon)] = FEATURE
        return roles, 'far-side-spotface-only'
    if name in {'relief-groove', 'neck'}:
        roles[:] = BASE
        roles[(points[:, 2] >= p['groove start'] - epsilon)
              & (points[:, 2] <= p['groove start'] + p['groove width'] + epsilon)] = FEATURE
        return roles, 'shaft-groove-surfaces'
    if category in {'hole', 'slot', 'recess', 'edge', 'corner'}:
        on_envelope = np.any(np.isclose(points, bounds[0], atol=epsilon, rtol=0)
                             | np.isclose(points, bounds[1], atol=epsilon, rtol=0), axis=1)
        roles[on_envelope] = BASE
        return roles, 'stock-envelope-and-cut-surfaces'
    if name == 'bezel':
        roles[points[:, 2] <= 8 + epsilon] = BASE
        return roles, 'raised-rim-above-housing'
    if category == 'protrusion':
        roles[:] = BASE
        if name in {'hub', 'spoke'}:
            radii = np.linalg.norm(points[:, :2], axis=1)
            radius = p['hub diameter'] / 2
            if name == 'hub':
                roles[radii <= radius + epsilon] = FEATURE
            else:
                roles[(radii > radius + .02) & (radii < p['rim inner diameter'] / 2 - .02)] = FEATURE
            return roles, 'wheel-hub-or-radial-members'
        if name in {'ledge', 'bracket'}:
            if name == 'ledge':
                roles[points[:, 1] < -p['wall thickness'] / 2 - epsilon] = FEATURE
            else:
                roles[points[:, 2] > p['thickness'] + epsilon] = FEATURE
            return roles, 'raised-ledge-or-upright'
        if name in {'tongue', 'mounting-ear'}:
            roles[points[:, 0] > p['base width'] / 2 + epsilon] = FEATURE
            return roles, 'projecting-side-feature'
        if 'base thickness' in p:
            top = bounds[0, 2] + p['base thickness']
        elif 'plate thickness' in p:
            top = bounds[0, 2] + p['plate thickness']
        elif name in {'boss', 'rib', 'gusset'}:
            top = 4
        elif name == 'plinth':
            top = p['base height']
        elif name == 'shoulder':
            radius = np.linalg.norm(points[:, :2], axis=1)
            roles[(np.abs(points[:, 2] - p['base length']) < epsilon)
                  & (radius > p['upper diameter'] / 2 + epsilon)] = FEATURE
            return roles, 'shaft-shoulder-face'
        else:
            roles[:] = FEATURE
            return roles, 'standalone-object'
        roles[points[:, 2] > top + epsilon] = FEATURE
        return roles, 'raised-feature-above-base'
    return roles, 'standalone-object'
