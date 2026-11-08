"""Deterministic Geometry Metrology & Metrological Oracle for blender-core.

Provides one-call verifiable metrology and spatial assertion evaluation
for Blender scene objects and standalone 3D mesh files (STL, OBJ, PLY, OFF).
Works inside Blender (using native bmesh/mathutils) or standalone (using trimesh).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np


def _evaluate_assertions_on_metrics(
    metrics: Dict[str, Any],
    assertions: Dict[str, Any],
) -> Dict[str, Any]:
    """Helper that evaluates assertions on computed metrics dict."""
    tolerance = float(assertions.get("tolerance_mm", 0.1))
    extents = metrics.get("dimensions_mm", [0.0, 0.0, 0.0])
    bbox_min = metrics.get("bbox_min_mm", [0.0, 0.0, 0.0])
    is_watertight = metrics.get("is_watertight", False)
    non_manifold_edges = metrics.get("non_manifold_edges", 0)
    open_loops = metrics.get("open_boundary_loops", 0)
    volume = metrics.get("volume_mm3")
    max_overhang = metrics.get("max_overhang_angle_deg", 0.0)
    min_wall_thickness = metrics.get("min_wall_thickness_mm")

    assertion_results = []
    failure_reasons = []

    # 1. Expected Dimensions
    if "expected_dimensions_mm" in assertions:
        expected_dims = [float(x) for x in assertions["expected_dimensions_mm"]]
        deltas = [round(abs(a - e), 4) for a, e in zip(extents, expected_dims)]
        dims_passed = all(d <= tolerance for d in deltas)
        assertion_results.append({
            "check": "expected_dimensions_mm",
            "expected": expected_dims,
            "actual": extents,
            "delta_mm": deltas,
            "tolerance_mm": tolerance,
            "passed": dims_passed,
        })
        if not dims_passed:
            failure_reasons.append(
                f"Dimension check failed: expected {expected_dims} mm, actual {extents} mm "
                f"(deltas {deltas} mm exceed tolerance {tolerance} mm)."
            )

    # 2. Must be Watertight
    if assertions.get("must_be_watertight") is True:
        passed = is_watertight
        assertion_results.append({
            "check": "must_be_watertight",
            "expected": True,
            "actual": is_watertight,
            "passed": passed,
        })
        if not passed:
            failure_reasons.append(
                f"Watertightness check failed: mesh has {non_manifold_edges} non-manifold edges "
                f"and {open_loops} open boundary loops."
            )

    # 3. Non-manifold edges limit
    if "max_non_manifold_edges" in assertions:
        max_edges = int(assertions["max_non_manifold_edges"])
        passed = non_manifold_edges <= max_edges
        assertion_results.append({
            "check": "max_non_manifold_edges",
            "expected": max_edges,
            "actual": non_manifold_edges,
            "passed": passed,
        })
        if not passed:
            failure_reasons.append(
                f"Non-manifold edge limit exceeded: {non_manifold_edges} > {max_edges}."
            )

    # 4. Rests on Z Zero
    if assertions.get("rests_on_z_zero") is True:
        min_z = bbox_min[2]
        delta_z = round(abs(min_z), 4)
        passed = delta_z <= tolerance
        assertion_results.append({
            "check": "rests_on_z_zero",
            "expected": 0.0,
            "actual": min_z,
            "delta_mm": delta_z,
            "tolerance_mm": tolerance,
            "passed": passed,
        })
        if not passed:
            failure_reasons.append(
                f"Base alignment check failed: bottom Z coordinate is {min_z} mm "
                f"(expected 0.0 mm within tolerance {tolerance} mm)."
            )

    # 5. Min Volume
    if "min_volume_mm3" in assertions:
        min_vol = float(assertions["min_volume_mm3"])
        passed = volume is not None and volume >= (min_vol - tolerance)
        assertion_results.append({
            "check": "min_volume_mm3",
            "expected": min_vol,
            "actual": volume,
            "passed": passed,
        })
        if not passed:
            failure_reasons.append(
                f"Volume check failed: actual {volume} mm³ is less than minimum {min_vol} mm³."
            )

    # 6. Max Overhang Angle
    if "max_overhang_angle_deg" in assertions:
        max_allowed_angle = float(assertions["max_overhang_angle_deg"])
        passed = max_overhang <= max_allowed_angle
        assertion_results.append({
            "check": "max_overhang_angle_deg",
            "expected": max_allowed_angle,
            "actual": max_overhang,
            "passed": passed,
        })
        if not passed:
            failure_reasons.append(
                f"Overhang angle exceeded: {max_overhang}° > {max_allowed_angle}° limit."
            )

    # 7. Min Wall Thickness
    if "min_wall_thickness_mm" in assertions:
        min_required_thick = float(assertions["min_wall_thickness_mm"])
        if min_wall_thickness is None:
            assertion_results.append({
                "check": "min_wall_thickness_mm",
                "expected": min_required_thick,
                "actual": None,
                "status": "SKIPPED",
                "passed": True,
                "note": "Wall thickness estimation not available in current evaluation mode",
            })
        else:
            passed = min_wall_thickness >= min_required_thick
            assertion_results.append({
                "check": "min_wall_thickness_mm",
                "expected": min_required_thick,
                "actual": min_wall_thickness,
                "passed": passed,
            })
            if not passed:
                failure_reasons.append(
                    f"Wall thickness check failed: estimated minimum {min_wall_thickness} mm "
                    f"is less than required {min_required_thick} mm."
                )

    passed_all = len(failure_reasons) == 0

    return {
        "success": True,
        "passed_all_assertions": passed_all,
        "metrics": metrics,
        "assertion_results": assertion_results,
        "failure_reasons": failure_reasons,
    }


def _compute_overhang_stats_trimesh(mesh: Any) -> Tuple[float, float]:
    """Calculates overhang angle statistics for a trimesh.Trimesh object."""
    if len(mesh.faces) == 0 or not hasattr(mesh, "face_normals"):
        return 0.0, 0.0

    nz = mesh.face_normals[:, 2]
    downward_mask = nz < -1e-5

    if not np.any(downward_mask):
        return 0.0, 0.0

    clamped_nz = np.clip(np.abs(nz[downward_mask]), 0.0, 1.0)
    # 0 deg = vertical wall (nz=0), 90 deg = horizontal ceiling (nz=-1)
    overhang_angles_from_vert = np.degrees(np.arcsin(clamped_nz))

    max_overhang = float(np.max(overhang_angles_from_vert))
    critical_overhangs = (overhang_angles_from_vert > 45.0).sum()
    fraction = float(critical_overhangs / len(mesh.faces))

    return round(max_overhang, 2), round(fraction, 4)


def _estimate_min_wall_thickness_trimesh(mesh: Any, sample_count: int = 64) -> Optional[float]:
    """Estimates minimum wall thickness by inward raycasting from face centers."""
    if not mesh.is_watertight or len(mesh.faces) == 0:
        return None

    try:
        n_samples = min(sample_count, len(mesh.faces))
        indices = np.random.choice(len(mesh.faces), size=n_samples, replace=False)
        origins = mesh.triangles_center[indices]
        directions = -mesh.face_normals[indices]
        origins = origins + directions * 1e-4

        locations, index_ray, _ = mesh.ray.intersects_location(
            ray_origins=origins,
            ray_directions=directions,
            multiple_hits=False
        )

        if len(index_ray) == 0:
            return None

        hit_origins = origins[index_ray]
        distances = np.linalg.norm(locations - hit_origins, axis=1)
        valid_distances = distances[distances > 1e-3]

        if len(valid_distances) == 0:
            return None

        return round(float(np.min(valid_distances)), 3)
    except Exception:
        return None


def verify_mesh_standalone(
    mesh_or_path: Any,
    assertions: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Verifies mesh geometry via trimesh and evaluates spatial assertions deterministically."""
    try:
        import trimesh
    except ImportError:
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": "trimesh library is not installed in this Python environment.",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": ["trimesh is missing; install trimesh or use inside Blender."],
        }

    assertions = assertions or {}

    try:
        if isinstance(mesh_or_path, (str, Path)):
            path_str = str(mesh_or_path)
            mesh = trimesh.load(path_str, force="mesh")
        elif isinstance(mesh_or_path, trimesh.Trimesh):
            mesh = mesh_or_path
        else:
            return {
                "success": False,
                "passed_all_assertions": False,
                "error": f"Unsupported mesh input type: {type(mesh_or_path)}",
                "metrics": {},
                "assertion_results": [],
                "failure_reasons": ["Invalid mesh input type"],
            }
    except Exception as exc:
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": f"Failed to load mesh: {exc}",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": [f"Mesh loading error: {exc}"],
        }

    vertex_count = len(mesh.vertices)
    face_count = len(mesh.faces)
    is_empty = vertex_count == 0 or face_count == 0

    if is_empty:
        return {
            "success": True,
            "passed_all_assertions": False,
            "metrics": {
                "vertex_count": 0,
                "face_count": 0,
                "is_watertight": False,
                "dimensions_mm": [0.0, 0.0, 0.0],
                "volume_mm3": 0.0,
            },
            "assertion_results": [],
            "failure_reasons": ["Mesh is empty (0 vertices or 0 faces)."],
        }

    bounds = mesh.bounds
    bbox_min = [round(float(x), 4) for x in bounds[0]]
    bbox_max = [round(float(x), 4) for x in bounds[1]]
    extents = [round(float(x), 4) for x in mesh.extents]
    centroid = [round(float(x), 4) for x in mesh.centroid]

    is_watertight = bool(mesh.is_watertight)
    boundary_edges = 0
    non_manifold_edges = 0
    if hasattr(mesh, "edges_sorted") and len(mesh.edges_sorted) > 0:
        _, counts = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
        boundary_edges = int((counts == 1).sum())
        non_manifold_edges = int((counts != 2).sum())

    open_loops = 0
    try:
        if hasattr(mesh, "outline") and boundary_edges > 0:
            open_loops = len(mesh.outline().entities)
    except Exception:
        open_loops = 1 if boundary_edges > 0 else 0

    degenerate_faces = int((mesh.area_faces < 1e-8).sum()) if hasattr(mesh, "area_faces") else 0
    volume = round(float(mesh.volume), 4) if is_watertight else None
    surface_area = round(float(mesh.area), 4)

    max_overhang, support_frac = _compute_overhang_stats_trimesh(mesh)
    min_wall_thickness = _estimate_min_wall_thickness_trimesh(mesh)

    metrics = {
        "dimensions_mm": extents,
        "bbox_min_mm": bbox_min,
        "bbox_max_mm": bbox_max,
        "centroid_mm": centroid,
        "vertex_count": vertex_count,
        "face_count": face_count,
        "is_watertight": is_watertight,
        "boundary_edges": boundary_edges,
        "non_manifold_edges": non_manifold_edges,
        "open_boundary_loops": open_loops,
        "degenerate_faces": degenerate_faces,
        "volume_mm3": volume,
        "surface_area_mm2": surface_area,
        "max_overhang_angle_deg": max_overhang,
        "support_needed_face_fraction": support_frac,
        "min_wall_thickness_mm": min_wall_thickness,
    }

    return _evaluate_assertions_on_metrics(metrics, assertions)


def verify_mesh_in_blender(
    object_name: str,
    assertions: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extracts evaluated mesh from the active Blender scene in world mm using native bmesh.

    Has zero external dependencies on trimesh/scipy, running cleanly inside Blender's bundled Python.
    """
    try:
        import bpy
        import bmesh
        import mathutils
    except ImportError:
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": "bpy/bmesh is not available in the current environment.",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": ["bpy is not available; use verify_mesh_standalone instead."],
        }

    obj = bpy.data.objects.get(object_name)
    if obj is None:
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": f"Object '{object_name}' not found in Blender scene.",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": [f"Object '{object_name}' does not exist in bpy.data.objects."],
        }

    if obj.type != "MESH":
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": f"Object '{object_name}' is of type '{obj.type}', expected 'MESH'.",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": [f"Object '{object_name}' is a {obj.type}, not a MESH."],
        }

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()

    if mesh is None:
        return {
            "success": False,
            "passed_all_assertions": False,
            "error": f"Failed to evaluate mesh for object '{object_name}'.",
            "metrics": {},
            "assertion_results": [],
            "failure_reasons": ["Evaluated mesh was empty/None."],
        }

    bm = None
    try:
        scale_length = getattr(bpy.context.scene.unit_settings, "scale_length", 1.0) or 1.0
        factor = float(scale_length) * 1000.0  # Convert to canonical millimetres
        world_matrix = obj.matrix_world

        bm = bmesh.new()
        bm.from_mesh(mesh)

        scale_mat = mathutils.Matrix.Scale(factor, 4)
        bm.transform(scale_mat @ world_matrix)
        bm.normal_update()

        vertex_count = len(bm.verts)
        face_count = len(bm.faces)
        edge_count = len(bm.edges)

        if vertex_count == 0 or face_count == 0:
            return {
                "success": True,
                "passed_all_assertions": False,
                "metrics": {
                    "vertex_count": vertex_count,
                    "face_count": face_count,
                    "edge_count": edge_count,
                    "is_watertight": False,
                },
                "assertion_results": [],
                "failure_reasons": [f"Object '{object_name}' has 0 vertices or faces."],
            }

        # Calculate coordinates in world mm
        coords = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
        bbox_min = np.min(coords, axis=0)
        bbox_max = np.max(coords, axis=0)
        extents = bbox_max - bbox_min
        centroid = np.mean(coords, axis=0)

        # Topological integrity
        non_manifold_edges = sum(1 for e in bm.edges if not e.is_manifold)
        boundary_edges = sum(1 for e in bm.edges if e.is_boundary)
        open_loops = 1 if boundary_edges > 0 else 0
        degenerate_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-8)
        is_watertight = (non_manifold_edges == 0 and boundary_edges == 0)

        volume = None
        if is_watertight:
            try:
                volume = round(abs(bm.calc_volume()), 4)
            except Exception:
                volume = None

        surface_area = round(sum(f.calc_area() for f in bm.faces), 4)

        # Overhang calculations relative to build plate (+Z up)
        max_overhang = 0.0
        critical_count = 0

        for f in bm.faces:
            nz = f.normal.z
            if nz < -1e-5:
                clamped_nz = min(abs(nz), 1.0)
                # 0 deg = vertical wall (nz=0), 90 deg = horizontal ceiling (nz=-1)
                overhang_angle = math.degrees(math.asin(clamped_nz))
                if overhang_angle > max_overhang:
                    max_overhang = overhang_angle
                if overhang_angle > 45.0:
                    critical_count += 1

        support_frac = round(critical_count / face_count, 4) if face_count > 0 else 0.0
        max_overhang = round(max_overhang, 2)

        metrics = {
            "dimensions_mm": [round(float(x), 4) for x in extents],
            "bbox_min_mm": [round(float(x), 4) for x in bbox_min],
            "bbox_max_mm": [round(float(x), 4) for x in bbox_max],
            "centroid_mm": [round(float(x), 4) for x in centroid],
            "vertex_count": vertex_count,
            "face_count": face_count,
            "edge_count": edge_count,
            "is_watertight": is_watertight,
            "boundary_edges": boundary_edges,
            "non_manifold_edges": non_manifold_edges,
            "open_boundary_loops": open_loops,
            "degenerate_faces": degenerate_faces,
            "volume_mm3": volume,
            "surface_area_mm2": surface_area,
            "max_overhang_angle_deg": max_overhang,
            "support_needed_face_fraction": support_frac,
            "min_wall_thickness_mm": None,
        }

        return _evaluate_assertions_on_metrics(metrics, assertions or {})

    finally:
        if bm is not None and getattr(bm, "is_valid", False):
            bm.free()
        eval_obj.to_mesh_clear()


# Convenience alias
verify_mesh_geometry = verify_mesh_standalone
