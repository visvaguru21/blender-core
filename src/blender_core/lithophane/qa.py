"""Evidence-backed geometry checks for generated lithophane artifacts."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Optional, Union
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

try:
    import trimesh
except ImportError:  # pragma: no cover - reported as a blocked gate
    trimesh = None


def _edge_incidence(faces: np.ndarray) -> np.ndarray:
    edges = np.vstack((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    edges = np.sort(edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return counts


def _component_volumes(vertices: np.ndarray, faces: np.ndarray) -> list[float]:
    """Compute indexed connected components without optional graph packages."""
    parent = np.arange(len(vertices), dtype=np.int64)

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = int(parent[index])
        return index

    def union(a: int, b: int) -> None:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    for a, b, c in faces:
        union(int(a), int(b))
        union(int(a), int(c))

    signed_by_root: Dict[int, float] = {}
    for face in faces:
        triangle = vertices[face]
        signed = float(np.dot(triangle[0], np.cross(triangle[1], triangle[2])) / 6.0)
        root = find(int(face[0]))
        signed_by_root[root] = signed_by_root.get(root, 0.0) + signed
    return list(signed_by_root.values())


def audit_mesh(
    vertices: np.ndarray,
    faces: np.ndarray,
    *,
    expected_width_mm: Optional[float] = None,
    expected_height_mm: Optional[float] = None,
    dimension_tolerance_mm: float = 0.05,
) -> Dict[str, Any]:
    """Audit the exact arrays that will be exported, without repairing them."""
    vertices = np.asarray(vertices)
    faces = np.asarray(faces)
    errors = []

    finite = bool(vertices.size and np.all(np.isfinite(vertices)))
    valid_faces = bool(
        faces.ndim == 2
        and faces.shape[1:] == (3,)
        and len(faces) > 0
        and np.issubdtype(faces.dtype, np.integer)
        and np.min(faces) >= 0
        and np.max(faces) < len(vertices)
    )
    if not finite:
        errors.append("Mesh has empty or non-finite vertex coordinates")
    if not valid_faces:
        errors.append("Mesh has empty or out-of-range triangle indices")

    result: Dict[str, Any] = {
        "status": "FAIL",
        "finite": finite,
        "vertex_count": int(len(vertices)) if vertices.ndim else 0,
        "face_count": int(len(faces)) if faces.ndim else 0,
        "errors": errors,
        "self_intersection_gate": "BLOCKED",
        "self_intersection_note": "No robust self-intersection backend is configured",
    }
    if not finite or not valid_faces:
        return result

    triangles = vertices[faces]
    twice_area = np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]),
        axis=1,
    )
    degenerate_count = int(np.count_nonzero(twice_area <= 1e-10))
    incidence = _edge_incidence(faces)
    boundary_edges = int(np.count_nonzero(incidence == 1))
    nonmanifold_edges = int(np.count_nonzero(incidence > 2))
    bounds = np.array([np.min(vertices, axis=0), np.max(vertices, axis=0)])
    extents = bounds[1] - bounds[0]

    result.update({
        "bounds_mm": bounds.tolist(),
        "extents_mm": extents.tolist(),
        "degenerate_face_count": degenerate_count,
        "boundary_edge_count": boundary_edges,
        "nonmanifold_edge_count": nonmanifold_edges,
    })

    dimensions_ok = True
    if expected_width_mm is not None:
        width_error = abs(float(extents[0]) - float(expected_width_mm))
        result["width_error_mm"] = width_error
        dimensions_ok = dimensions_ok and width_error <= dimension_tolerance_mm
    if expected_height_mm is not None:
        height_error = abs(float(extents[2]) - float(expected_height_mm))
        result["height_error_mm"] = height_error
        dimensions_ok = dimensions_ok and height_error <= dimension_tolerance_mm
    result["dimensions_ok"] = bool(dimensions_ok)

    if trimesh is None:
        result.update({
            "topology_gate": "BLOCKED",
            "topology_note": "trimesh is unavailable",
            "status": "BLOCKED",
        })
        return result

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    component_volumes = _component_volumes(vertices, faces)
    winding_consistent = bool(mesh.is_winding_consistent)
    watertight = bool(mesh.is_watertight)
    positive_components = bool(component_volumes and all(v > 0.0 for v in component_volumes))
    single_component = len(component_volumes) == 1
    result.update({
        "watertight": watertight,
        "winding_consistent": winding_consistent,
        "component_count": int(len(component_volumes)),
        "component_volumes_mm3": component_volumes,
        "positive_component_volumes": positive_components,
        "single_component": single_component,
    })

    if degenerate_count:
        errors.append(f"{degenerate_count} degenerate triangle(s)")
    if boundary_edges or nonmanifold_edges:
        errors.append(
            f"edge incidence failed: {boundary_edges} boundary, {nonmanifold_edges} non-manifold"
        )
    if not winding_consistent:
        errors.append("Triangle winding is inconsistent")
    if not positive_components:
        errors.append("One or more components have non-positive signed volume")
    if not single_component:
        errors.append(f"Expected one connected component, found {len(component_volumes)}")
    if not dimensions_ok:
        errors.append("Export dimensions exceed the numerical tolerance")

    passed = bool(
        watertight
        and winding_consistent
        and positive_components
        and single_component
        and degenerate_count == 0
        and boundary_edges == 0
        and nonmanifold_edges == 0
        and dimensions_ok
    )
    result["topology_gate"] = "PASS" if passed else "FAIL"
    result["status"] = "PASS" if passed else "FAIL"
    return result


def audit_stl(path: Union[str, Path], **kwargs: Any) -> Dict[str, Any]:
    """Reload and audit the published STL rather than trusting in-memory output."""
    artifact = Path(path)
    if not artifact.is_file():
        return {"status": "FAIL", "errors": [f"Artifact not found: {artifact}"]}
    if trimesh is None:
        return {"status": "BLOCKED", "errors": ["trimesh is unavailable"]}
    # STL has no shared-vertex table. Reload with trimesh's normal vertex
    # welding so edge-incidence checks operate on the encoded surface.
    loaded = trimesh.load_mesh(str(artifact), process=True)
    result = audit_mesh(np.asarray(loaded.vertices), np.asarray(loaded.faces), **kwargs)
    blob = artifact.read_bytes()
    result.update({
        "artifact_path": str(artifact),
        "artifact_bytes": len(blob),
        "sha256": sha256(blob).hexdigest(),
        "reload_processing": "trimesh process=True (STL vertex welding)",
    })
    return result


def audit_3mf(
    path: Union[str, Path], *, expected_vertex_count: int,
    expected_face_count: int, expected_bounds_mm: np.ndarray,
    dimension_tolerance_mm: float = 0.05,
) -> Dict[str, Any]:
    """Read the serialized geometry-only 3MF and check units, counts and bounds.

    This is a format round trip, not a slicer import or print-process check.
    """
    artifact = Path(path)
    errors: list[str] = []
    if not artifact.is_file():
        return {"status": "FAIL", "errors": [f"Artifact not found: {artifact}"]}
    vertex_count = face_count = build_items = 0
    min_xyz = np.full(3, np.inf)
    max_xyz = np.full(3, -np.inf)
    max_face_index = -1
    unit = None
    try:
        with zipfile.ZipFile(artifact) as package:
            with package.open("3D/3dmodel.model") as model:
                for event, element in ET.iterparse(model, events=("start", "end")):
                    tag = element.tag.rsplit("}", 1)[-1]
                    if event == "start" and tag == "model":
                        unit = element.attrib.get("unit")
                    if event != "end":
                        continue
                    if tag == "vertex":
                        xyz = np.array([float(element.attrib[axis]) for axis in ("x", "y", "z")])
                        if not np.all(np.isfinite(xyz)):
                            errors.append("Non-finite vertex in 3MF")
                        min_xyz = np.minimum(min_xyz, xyz)
                        max_xyz = np.maximum(max_xyz, xyz)
                        vertex_count += 1
                    elif tag == "triangle":
                        indices = [int(element.attrib[key]) for key in ("v1", "v2", "v3")]
                        if min(indices) < 0:
                            errors.append("Negative triangle index in 3MF")
                        max_face_index = max(max_face_index, *indices)
                        face_count += 1
                    elif tag == "item":
                        build_items += 1
                    element.clear()
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as exc:
        errors.append(f"3MF could not be decoded: {type(exc).__name__}")

    if unit != "millimeter":
        errors.append("3MF model unit is not millimeter")
    if build_items != 1:
        errors.append(f"Expected one 3MF build item, found {build_items}")
    if vertex_count != expected_vertex_count or face_count != expected_face_count:
        errors.append("3MF vertex or triangle count differs from exported mesh")
    if max_face_index >= vertex_count:
        errors.append("3MF triangle index exceeds vertex count")
    bounds = np.array([min_xyz, max_xyz])
    if not np.all(np.isfinite(bounds)) or not np.allclose(
        bounds, expected_bounds_mm, atol=dimension_tolerance_mm, rtol=0,
    ):
        errors.append("3MF bounds differ from exported mesh")
    blob = artifact.read_bytes()
    return {
        "status": "FAIL" if errors else "PASS",
        "errors": errors,
        "unit": unit,
        "build_items": build_items,
        "vertex_count": vertex_count,
        "face_count": face_count,
        "bounds_mm": bounds.tolist(),
        "artifact_path": str(artifact),
        "artifact_bytes": len(blob),
        "sha256": sha256(blob).hexdigest(),
        "slicer_import": "BLOCKED",
    }
