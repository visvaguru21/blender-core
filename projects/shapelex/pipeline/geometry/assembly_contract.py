"""Assembly evidence generated from actual BREP solids, never a nominal claim."""
from __future__ import annotations

import math


def assembly_measurements(shape, entry_id):
    solids = list(shape.solids())
    if not solids:
        raise ValueError(f'{entry_id}: a solid illustration must contain at least one solid')
    components = []
    for i, solid in enumerate(solids):
        box = solid.bounding_box()
        volume = float(solid.volume)
        if not solid.is_valid or not math.isfinite(volume) or volume <= 0:
            raise ValueError(f'{entry_id}: assembly component {i} is invalid')
        components.append({'index':i, 'volumeMm3':volume,
                           'boundsMm':[[box.min.X,box.min.Y,box.min.Z],
                                       [box.max.X,box.max.Y,box.max.Z]]})
    # Use overlapping bounding boxes only as a broad phase. Actual intersections
    # are measured in the CAD kernel; close boxes are not evidence of interference.
    intersections = []
    for i, a in enumerate(solids):
        aa = components[i]['boundsMm']
        for j in range(i+1,len(solids)):
            bb = components[j]['boundsMm']
            if any(min(aa[1][k],bb[1][k])-max(aa[0][k],bb[0][k]) <= 1e-7 for k in range(3)):
                continue
            common = a.intersect(solids[j])
            if common is None:volume=0.0
            elif isinstance(common,list):volume=sum(abs(float(s.volume)) for item in common for s in item.solids())
            else:volume=sum(abs(float(s.volume)) for s in common.solids())
            if not math.isfinite(volume):raise ValueError(f'{entry_id}: non-finite component intersection')
            intersections.append({'components':[i,j],'volumeMm3':volume})
            if volume>1e-6:
                raise ValueError(f'{entry_id}: separate components {i} and {j} overlap by {volume:.6g} mm3; fuse intended material or separate the assembly illustration')
    return {'componentCount':len(solids),'components':components,
            'interferenceCheck':'BREP solid intersections; tolerance 0.000001 mm3',
            'intersections':intersections,'interferenceFreeAtShownPosition':True,
            'motionOrPhysicalFitVerified':False}
