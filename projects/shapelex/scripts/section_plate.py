"""Compose registered STL section evidence into the fixed catalogue plate."""
import html
import math

INSET_BOX = (1150, 650, 1552, 960)


def cad_image_layout(anchors):
    width, height = 770 * 4 / 3, 770
    left = 96 if anchors.get('sectionView') else 96 + (1408 - width) / 2
    return left, 180, width, height


def boxes_overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def simplify_polyline(points, tolerance=0.25):
    """Douglas–Peucker simplification in plate pixels, preserving endpoints."""
    if len(points) <= 2:
        return points
    start, end = points[0], points[-1]
    dx, dy = end[0] - start[0], end[1] - start[1]
    length2 = dx * dx + dy * dy
    maximum, split = -1.0, -1
    for index, point in enumerate(points[1:-1], 1):
        if length2:
            t = max(0.0, min(1.0, ((point[0]-start[0])*dx + (point[1]-start[1])*dy) / length2))
            distance2 = (point[0] - start[0] - t*dx)**2 + (point[1] - start[1] - t*dy)**2
        else:
            distance2 = (point[0]-start[0])**2 + (point[1]-start[1])**2
        if distance2 > maximum:
            maximum, split = distance2, index
    if maximum <= tolerance * tolerance:
        return [start, end]
    return (simplify_polyline(points[:split+1], tolerance)[:-1]
            + simplify_polyline(points[split:], tolerance))


def simplify_closed(points, tolerance=0.25):
    """Simplify a closed contour by splitting at its farthest vertex."""
    if len(points) <= 5:
        return points
    anchor = max(range(1, len(points)-1), key=lambda i:
                 (points[i][0]-points[0][0])**2 + (points[i][1]-points[0][1])**2)
    first = simplify_polyline(points[:anchor+1], tolerance)
    second = simplify_polyline(points[anchor:], tolerance)
    return first[:-1] + second[:-1] + [points[0]]


def section_markup(anchors):
    section = anchors.get('sectionView')
    if not section:
        return ''
    if section['sourceStlSha256'] != anchors['sourceStlSha256']:
        raise ValueError('Section and main view refer to different source meshes')
    axes = ['xyz'.index(axis) for axis in section['plotAxes']]
    lower, upper = section['plotBoundsMm']
    left, top, right, bottom = INSET_BOX
    width, height = upper[0] - lower[0], upper[1] - lower[1]
    scale = min((right - left - 40) / width, (bottom - top - 90) / height)
    cx, cy = (left + right) / 2, top + 64 + (bottom - top - 90) / 2

    def project(point):
        x = cx + (point[axes[0]] - (lower[0] + upper[0]) / 2) * scale
        y = cy - (point[axes[1]] - (lower[1] + upper[1]) / 2) * scale
        if not all(math.isfinite(value) for value in (x, y)):
            raise ValueError('Non-finite section projection')
        return (x, y)

    paths, feature_segments = [], []
    for contour in section['contours']:
        points = [project(point) for point in contour['worldMm']]
        reduced = simplify_closed(points)
        paths.append('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in reduced) + 'Z')
        roles = contour['segmentRoles']
        runs, active = [], []
        for index, role in enumerate(roles):
            if role == 1:
                if not active:
                    active.append(points[index])
                active.append(points[index+1])
            elif active:
                runs.append(active)
                active = []
        if active:
            runs.append(active)
        if len(runs) > 1 and roles[0] == 1 and roles[-1] == 1:
            runs = [runs[-1] + runs[0][1:]] + runs[1:-1]
        feature_segments.extend(
            'M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in simplify_polyline(run))
            for run in runs if len(run) >= 2
        )
    path = ' '.join(paths)
    coordinate = section['planeCoordinateMm']
    caption = html.escape(f"{section['normalAxis'].upper()} = {coordinate:g} mm · {''.join(section['plotAxes']).upper()} plane")
    top_view=section['kind']=='measured-stl-top-view'
    title='TOP VIEW' if top_view else 'SECTION A–A'
    hatch='' if top_view else 'url(#section-hatch)'
    material_fill='#c9cdd2' if top_view else hatch
    caption='XY TOP VIEW · actual STL outline' if top_view else caption
    defs=(
        '<defs><pattern id="section-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="6" height="6" fill="#c9cdd2"/>'
        '<path d="M0 0V6" stroke="#6b7280" stroke-width="1"/></pattern></defs>'
    ) if not top_view else ''
    return (
        f'<g class="measured-section" data-source-stl-sha256="{section["sourceStlSha256"]}">'
        + defs
        + f'<rect x="{left}" y="{top}" width="{right-left}" height="{bottom-top}" rx="8" fill="#fff" stroke="#e3e9ed"/>'
        + f'<text x="{left+16}" y="{top+27}" class="section-title" font-size="20" font-weight="700">{title}</text>'
        + f'<text x="{left+16}" y="{top+49}" class="section-plane" font-size="14">{caption}</text>'
        + f'<path class="section-material" d="{path}" fill="{material_fill}" fill-rule="evenodd" stroke="#1f2937" stroke-width="1.5"/>'
        + f'<path class="section-feature" d="{" ".join(feature_segments)}" fill="none" stroke="#ff7a1a" stroke-width="3"/>'
        + '</g>'
    )
