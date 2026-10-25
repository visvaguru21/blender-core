"""Principal-plane sections of the actual measured STL, for plate insets."""
import numpy as np
from material_roles import FEATURE, face_roles

SECTION_CATEGORIES = {'hole', 'recess', 'edge', 'corner'}


def section_view(mesh, record, feature_focus=None):
    if (record.get('category') not in SECTION_CATEGORIES
            and record.get('id') != 'bezel'
            and not (record.get('category') == 'thread-fastener' and 'pitch' in record.get('parameters', {}))):
        return None
    name, category, p = record['id'], record['category'], record.get('parameters', {})
    center = mesh.bounds.mean(axis=0)
    axis = 1
    if category == 'hole':
        axis = 0 if name == 'cross-hole' else 1
        if name == 'drain-hole': center[1] = -p['y offset']
    elif category == 'recess':
        axis = 0 if name in {'u-groove','flute','channel','chase','reveal','rabbet','undercut','spline-groove-woodwork','drainage-groove'} else 1
    elif category == 'corner' or name in {'fillet','outside-corner-radius','dog-bone-relief'}:
        axis = 2
    elif category == 'edge':
        axis = 0
    normal = np.eye(3)[axis]

    def extract(origin):
        path = mesh.section(plane_origin=origin, plane_normal=normal)
        if path is None:
            raise ValueError(f"{name}: section plane does not intersect the measured mesh")
        contours = []
        for raw in path.discrete:
            points = np.asarray(raw)
            if len(points) < 4 or not np.isfinite(points).all() or np.linalg.norm(points[0] - points[-1]) > 1e-4:
                raise ValueError(f"{name}: section contour is open or non-finite")
            midpoints = (points[:-1] + points[1:]) / 2
            roles, _ = face_roles(record, midpoints, mesh.bounds)
            contours.append({'worldMm': np.round(points, 6).tolist(), 'segmentRoles': roles.tolist()})
        if not contours:
            raise ValueError(f"{name}: section has no closed contours")
        return contours

    contours = extract(center)
    if feature_focus and category in {'edge','corner'} and not any(FEATURE in c['segmentRoles'] for c in contours):
        center[axis] = feature_focus['worldMm'][axis]
        contours = extract(center)
    plot_axes = [0, 2] if axis == 1 else [1, 2] if axis == 0 else [0, 1]
    points = np.concatenate([np.asarray(contour['worldMm'])[:, plot_axes] for contour in contours])
    bounds = [points.min(axis=0).tolist(), points.max(axis=0).tolist()]
    if np.any(np.asarray(bounds[1]) - bounds[0] <= 1e-6):
        raise ValueError(f'{name}: section has zero projected area')
    return {'kind':'measured-stl-top-view' if name=='fillet' else 'measured-stl-section', 'sourceStlSha256':record['stlSha256'],
            'normalAxis':'xyz'[axis], 'planeCoordinateMm':round(float(center[axis]),6),
            'plotAxes':['xyz'[i] for i in plot_axes], 'plotBoundsMm':bounds,
            'contours':contours}
