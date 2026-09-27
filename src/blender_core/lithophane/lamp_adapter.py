"""Versioned JoyVision collar and an opt-in, fused lithophane mounting apron.

Coordinates are millimetres, Z up. The original coupon defines the mating
surface; neither a live Blender file nor the historical project is a dependency.
Blender is imported only by the assembly function.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

import numpy as np

PROFILE_ID = "philips_joyvision_27_32_v1"
COLLAR_CENTER_Y_MM = 38.0
COLLAR_OUTER_RADIUS_MM = 26.2
COLLAR_HEIGHT_MM = 3.0
BASE_HEIGHT_MM = 2.7
PANEL_BACK_APEX_Y_MM = 72.3
PROFILE_SOURCE = "philips-lamp-lithophane-base/scripts/export_collar_fit_3mf.py:coupon_mesh(27.0)"


def collar_mesh() -> tuple[np.ndarray, np.ndarray]:
    """The fitted 27/32 mm U collar, including its original 64 arc stations.

    Preserve the coupon's coordinates and triangulation. Its local Y=0 datum
    is placed at assembly Y=38, matching the lamp project.
    """
    lower_r, upper_r, outer_r = 13.5, 16.0, COLLAR_OUTER_RADIUS_MM
    stations = [
        ((lower_r + 1.2, -5.0), (upper_r + 1.2, -5.0), (outer_r, -5.0)),
        ((lower_r, -3.8), (upper_r, -3.8), (outer_r, -3.8)),
        ((lower_r, 0.0), (upper_r, 0.0), (outer_r, 0.0)),
    ]
    for i in range(1, 65):
        angle = math.pi * i / 64
        c, s = math.cos(angle), math.sin(angle)
        stations.append(((lower_r * c, lower_r * s),
                         (upper_r * c, upper_r * s),
                         (outer_r * c, outer_r * s)))
    stations.extend([
        ((-lower_r, -3.8), (-upper_r, -3.8), (-outer_r, -3.8)),
        ((-lower_r - 1.2, -5.0), (-upper_r - 1.2, -5.0), (-outer_r, -5.0)),
    ])
    vertices = []
    for inner_bottom, inner_top, outer in stations:
        vertices.extend([(*inner_bottom, 0.0), (*outer, 0.0),
                         (*outer, COLLAR_HEIGHT_MM), (*inner_top, COLLAR_HEIGHT_MM)])
    faces = []
    for i in range(len(stations) - 1):
        for j in range(4):
            a, b = i * 4 + j, (i + 1) * 4 + j
            c, d = (i + 1) * 4 + (j + 1) % 4, i * 4 + (j + 1) % 4
            faces.extend([(a, b, c), (a, c, d)])
    faces.extend([(0, 3, 2), (0, 2, 1)])
    last = (len(stations) - 1) * 4
    faces.extend([(last, last + 1, last + 2), (last, last + 2, last + 3)])
    v, f = np.asarray(vertices, dtype=np.float64), np.asarray(faces, dtype=np.int32)
    # The coupon's four end-cap triangles initially have reversed winding;
    # reproduce its fix_normals correction without importing trimesh/networkx.
    f[-4:] = f[-4:, ::-1]
    if np.einsum("ij,ij->i", v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]])).sum() < 0:
        f = f[:, ::-1].copy()
    v[:, 1] += COLLAR_CENTER_Y_MM
    return v, f


def collar_profile_hash() -> str:
    """Stable hash of canonical little-endian coordinates and triangle indices."""
    v, f = collar_mesh()
    return hashlib.sha256(v.astype("<f8").tobytes() + f.astype("<i4").tobytes()).hexdigest()


def panel_y_offset_mm(spec: Any) -> float:
    radius = (spec.width_mm + 2 * spec.border_width_mm) / math.radians(spec.arc_angle_deg)
    return PANEL_BACK_APEX_Y_MM - radius


def base_outline(spec: Any) -> np.ndarray:
    """Apron outside the mating region, overlapping collar and lower frame.

    Its nearest collar radius is 24.5 mm, leaving at least 8.5 mm from the
    largest 16 mm mating radius. No plate is placed across the lamp opening.
    """
    radius = (spec.width_mm + 2 * spec.border_width_mm) / math.radians(spec.arc_angle_deg)
    angle = math.radians(spec.arc_angle_deg)
    # Submillimetre stations avoid visibly faceting the curved lower apron.
    theta = np.linspace(-angle / 2, angle / 2, 193)
    outer_r = radius + spec.frame_thickness_mm + 0.4
    panel_edge = np.column_stack((outer_r * np.sin(theta),
                                 outer_r * np.cos(theta) + panel_y_offset_mm(spec)))
    inner_angle = np.linspace(0.0, math.pi, 129)
    inner_edge = np.column_stack((24.5 * np.cos(inner_angle),
                                 COLLAR_CENTER_Y_MM + 24.5 * np.sin(inner_angle)))
    return np.vstack((panel_edge, inner_edge))


def _check_spec(spec: Any) -> None:
    """Defense at the Blender boundary even for directly constructed specs."""
    spec.validate()
    if getattr(spec, "lamp_adapter_id", None) != PROFILE_ID:
        raise ValueError(f"Unsupported lamp adapter; expected {PROFILE_ID}")


def attach_lamp_adapter(panel_obj: Any, spec: Any) -> dict[str, Any]:
    """Fuse and validate an adapter on a generated, untransformed panel.

    Success replaces only ``panel_obj.data``. Failure raises and leaves its
    original mesh intact; unrelated scene objects, selection and units survive.
    """
    _check_spec(spec)
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree

    if panel_obj.type != "MESH" or panel_obj.modifiers:
        raise ValueError("Adapter input must be an unmodified generated mesh")
    if any(abs(panel_obj.matrix_world[i][j] - Matrix.Identity(4)[i][j]) > 1e-8
           for i in range(4) for j in range(4)):
        raise ValueError("Adapter input must use the generated millimetre coordinate system")
    owned_objects, owned_meshes = [], []
    collection = panel_obj.users_collection[0] if panel_obj.users_collection else bpy.context.scene.collection

    def make_object(name, vertices, faces):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        owned_meshes.append(mesh)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        owned_objects.append(obj)
        return obj

    def normalise(mesh):
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            # Exact intersections of coplanar bed and apron faces can leave duplicated
            # coordinates and zero-width slivers. Weld below 0.0001 mm and dissolve degenerates.
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            # Iteratively collapse shortest edges of any remaining degenerate faces (area <= 1e-8 mm^2)
            for _ in range(10):
                bm.faces.ensure_lookup_table()
                bm.edges.ensure_lookup_table()
                bad = [face for face in bm.faces if face.calc_area() <= 1e-8]
                if not bad:
                    break
                edges_to_collapse = set()
                for face in bad:
                    shortest = min(face.edges, key=lambda e: e.calc_length())
                    if shortest.calc_length() <= 0.001:
                        edges_to_collapse.add(shortest)
                if not edges_to_collapse:
                    for face in bad:
                        edges_to_collapse.add(min(face.edges, key=lambda e: e.calc_length()))
                for edge in list(edges_to_collapse):
                    if edge.is_valid:
                        bmesh.ops.collapse(bm, edges=[edge])
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()

    def union(target, other):
        modifier = target.modifiers.new("JoyVision_Exact_Union", "BOOLEAN")
        modifier.operation = "UNION"
        modifier.solver = "EXACT"
        modifier.object = other
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()
        result = bpy.data.meshes.new_from_object(target.evaluated_get(depsgraph), depsgraph=depsgraph)
        owned_meshes.append(result)
        target.modifiers.remove(modifier)
        target.data = result

    try:
        source_vertices = np.empty(len(panel_obj.data.vertices) * 3, dtype=np.float64)
        panel_obj.data.vertices.foreach_get("co", source_vertices)
        source_vertices = source_vertices.reshape(-1, 3)
        source_vertices[:, 1] += panel_y_offset_mm(spec)
        source_faces = [tuple(p.vertices) for p in panel_obj.data.polygons]
        working = make_object("JoyVision_Working_Panel", source_vertices.tolist(), source_faces)
        cv, cf = collar_mesh()
        collar = make_object("JoyVision_Canonical_Collar", cv.tolist(), cf.tolist())
        outline = base_outline(spec)
        n = len(outline)
        bv = np.vstack((np.column_stack((outline, np.zeros(n))),
                        np.column_stack((outline, np.full(n, BASE_HEIGHT_MM)))))
        bf = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        bf.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        base = make_object("JoyVision_Connecting_Apron", bv.tolist(), bf)
        normalise(base.data)
        # The two small solids are fused first to avoid evaluating the large
        # photo mesh twice. No remesh/decimation touches the fitted collar.
        union(collar, base)
        normalise(collar.data)
        union(working, collar)
        normalise(working.data)

        bm = bmesh.new()
        try:
            bm.from_mesh(working.data)
            bm.verts.ensure_lookup_table()
            nonmanifold = sum(not e.is_manifold for e in bm.edges)
            inconsistent = sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
            degenerates = sum(f.calc_area() <= 1e-8 for f in bm.faces)
            volume = bm.calc_volume(signed=True)
            unseen = set(bm.verts)
            components = 0
            while unseen:
                components += 1
                todo = [unseen.pop()]
                while todo:
                    for edge in todo.pop().link_edges:
                        for vertex in edge.verts:
                            if vertex in unseen:
                                unseen.remove(vertex)
                                todo.append(vertex)
            tree = BVHTree.FromBMesh(bm)
            collar_tree = BVHTree.FromPolygons(cv.tolist(), cf.tolist(), all_triangles=True)
            # Every original mating vertex and every mating triangle centroid.
            mating_faces = np.concatenate([cf[i * 8 + 6:i * 8 + 8]
                                           for i in range(len(cv) // 4 - 1)])
            mating_samples = np.vstack((cv[np.unique(mating_faces)], cv[mating_faces].mean(axis=1)))
            mating_errors = [tree.find_nearest(Vector(p))[3] for p in mating_samples]
            # First intersections from inside the opening catch a filled hole,
            # even if its old inner surface still exists as internal geometry.
            opening_errors, opening_clearances = [], []
            for z in (0.1, 1.5, 2.9):
                for angle in np.linspace(0, math.pi, 129):
                    origin = Vector((0, COLLAR_CENTER_Y_MM, z))
                    direction = Vector((math.cos(angle), math.sin(angle), 0))
                    expected = collar_tree.ray_cast(origin, direction, 100)[3]
                    actual = tree.ray_cast(origin, direction, 100)[3]
                    opening_errors.append(abs(actual - expected) if actual is not None and expected is not None else math.inf)
                    if actual is not None:
                        opening_clearances.append(actual)
                # The slide-on mouth must remain open towards negative Y.
                if tree.ray_cast(Vector((0, COLLAR_CENTER_Y_MM, z)), Vector((0, -1, 0)), 100)[0] is not None:
                    opening_errors.append(math.inf)
            # All original vertices outside the contact band must survive.
            photo_vertices = source_vertices[source_vertices[:, 2] > BASE_HEIGHT_MM + 0.01]
            photo_errors = [tree.find_nearest(Vector(p))[3] for p in photo_vertices]
            coordinates = np.array([tuple(v.co) for v in bm.verts])
            finite = bool(np.isfinite(coordinates).all())
            bounds = np.array([coordinates.min(axis=0), coordinates.max(axis=0)])
            report = {
                "status": "PASS", "profile_id": PROFILE_ID,
                "profile_source": PROFILE_SOURCE, "profile_sha256": collar_profile_hash(),
                "units": "mm", "blender_version": bpy.app.version_string,
                "panel_translation_mm": [0.0, panel_y_offset_mm(spec), 0.0],
                "collar_lower_opening_mm": 27.0, "collar_upper_opening_mm": 32.0,
                "collar_height_mm": COLLAR_HEIGHT_MM, "base_height_mm": BASE_HEIGHT_MM,
                "bounds_mm": bounds.tolist(), "dimensions_mm": (bounds[1] - bounds[0]).tolist(),
                "vertex_count": len(bm.verts), "face_count": len(bm.faces),
                "component_count": components, "non_manifold_edges": nonmanifold,
                "inconsistent_edges": inconsistent, "degenerate_faces": degenerates,
                "signed_volume_mm3": volume, "finite": finite,
                "mating_surface_sample_count": len(mating_samples),
                "mating_surface_max_error_mm": max(mating_errors, default=math.inf),
                "opening_ray_count": len(opening_errors),
                "opening_max_error_mm": max(opening_errors, default=math.inf),
                "opening_min_radial_clearance_mm": min(opening_clearances, default=0),
                "panel_preservation_vertex_count": len(photo_vertices),
                "panel_preservation_max_error_mm": max(photo_errors, default=math.inf),
                "preservation_tolerance_mm": 0.001,
                "photo_surface_coverage": "All original panel vertices above Z=2.71 mm; no surface resampling or remesh",
                "self_intersection_gate": "BLOCKED",
                "self_intersection_note": "No independent robust self-intersection backend is configured",
                "physical_fit_gate": "BLOCKED",
                "physical_fit_note": "Canonical fitted coupon preserved; new assembled print has not been physically tested",
            }
            passed = (finite and components == 1 and nonmanifold == 0 and inconsistent == 0
                      and degenerates == 0 and volume > 0
                      and report["mating_surface_max_error_mm"] <= 0.001
                      and report["opening_max_error_mm"] <= 0.001
                      and report["panel_preservation_max_error_mm"] <= 0.001)
            if not passed:
                report["status"] = "FAIL"
                raise ValueError(f"JoyVision adapter geometry verification failed: {report}")
        finally:
            bm.free()
        result_mesh = working.data
        # Retain the panel's existing material assignments.
        result_mesh.materials.clear()
        for material in panel_obj.data.materials:
            result_mesh.materials.append(material)
        panel_obj.data = result_mesh
        owned_meshes.remove(result_mesh)
        panel_obj["lamp_adapter_id"] = PROFILE_ID
        return report
    finally:
        for obj in owned_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in owned_meshes:
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
