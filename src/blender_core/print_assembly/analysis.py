"""Geometric candidate search; these scores are never slicer savings."""

import hashlib
import json
from pathlib import Path

import numpy as np


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def checked_mesh(path):
    import trimesh

    mesh = trimesh.load_mesh(path, process=True)
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError("Expected a finite, nonempty triangle mesh")
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume <= 0:
        raise ValueError("A closed, consistently wound, positive-volume solid is required")
    if len(mesh.split(only_watertight=False)) != 1:
        raise ValueError("Each part must be one connected solid")
    return mesh


def orientation_candidates(mesh, build_volume=(256, 256, 256), overhang_degrees=45, bed_tolerance_mm=0.25):
    """Six orthogonal orientations, with each rotation actually represented in a matrix."""
    import trimesh

    results = []
    for up in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
        rotation = trimesh.geometry.align_vectors(up, (0, 0, 1))
        moved = mesh.copy()
        moved.apply_transform(rotation)
        shift = np.eye(4)
        shift[:3, 3] = [-moved.bounds[0, 0], -moved.bounds[0, 1], -moved.bounds[0, 2]]
        transform = shift @ rotation
        moved.apply_transform(shift)
        bed_faces = moved.triangles[:, :, 2].max(axis=1) <= bed_tolerance_mm
        down = moved.face_normals[:, 2] < -np.cos(np.radians(overhang_degrees))
        unsupported = float(moved.area_faces[down & ~bed_faces].sum())
        footprint = moved.extents
        # Try the in-plane quarter turn as well for rectangular build envelopes.
        fit = bool(np.all(footprint <= build_volume))
        if not fit and np.all(footprint[[1, 0, 2]] <= build_volume):
            turn = trimesh.transformations.rotation_matrix(np.pi / 2, (0, 0, 1))
            moved.apply_transform(turn)
            translate = np.eye(4)
            translate[:3, 3] = -moved.bounds[0]
            moved.apply_transform(translate)
            transform = translate @ turn @ transform
            footprint = moved.extents
            fit = True
        results.append(dict(
            transform=transform.tolist(), inverse_transform=np.linalg.inv(transform).tolist(),
            heuristic_overhang_area_mm2=unsupported,
            bed_contact_area_mm2=float(moved.area_faces[bed_faces].sum()),
            dimensions_mm=footprint.tolist(), envelope_fits=fit,
            evidence_kind="HEURISTIC_ESTIMATE",
        ))
    return sorted(results, key=lambda x: (not x["envelope_fits"], x["heuristic_overhang_area_mm2"], -x["bed_contact_area_mm2"], x["dimensions_mm"][2]))


def cut_proposals(mesh, limit=6):
    """Bounded search seeds; the slicer and connector feasibility decide usefulness."""
    proposals = []
    for axis in (2, 0, 1):
        low, high = mesh.bounds[:, axis]
        for fraction in (0.5, 0.33):
            point = mesh.bounds.mean(axis=0)
            point[axis] = low + fraction * (high - low)
            normal = np.eye(3)[axis]
            proposals.append(dict(origin_mm=point.tolist(), normal=normal.tolist(),
                                  reason="Bounded planar search seed; benefit and joint feasibility unverified"))
    return proposals[:limit]
