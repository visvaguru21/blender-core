"""Declarative Parametric CAD and CSG Engine for Blender.

Eliminates fragile low-level bmesh and raw bpy.ops scripting for AI models.
Provides atomic, high-level tools for parametric solids, booleans, holes,
fillets/chamfers with geometric edge filters, and spatial snapping.
"""

from __future__ import annotations

import math
import uuid
from typing import Any, Dict, List, Optional


def _get_scene_factor(bpy_module: Any) -> float:
    """Returns factor to convert world millimetres to Blender internal coordinates."""
    scale_length = getattr(bpy_module.context.scene.unit_settings, "scale_length", 1.0) or 1.0
    # 1 Blender unit = scale_length * 1000 mm
    # So 1 mm in Blender units = 1.0 / (scale_length * 1000.0)
    return 1.0 / (float(scale_length) * 1000.0)


def cad_primitive_add(
    shape: str,
    name: str,
    dimensions_mm: List[float],
    location_mm: Optional[List[float]] = None,
    rotation_deg: Optional[List[float]] = None,
    align_z0: bool = True,
) -> Dict[str, Any]:
    """Adds a parametric CAD solid with exact dimensions in millimetres.

    Args:
        shape: Primitive type: 'box', 'cylinder', 'sphere', 'cone', 'torus'.
        name: Name to assign to the created object.
        dimensions_mm: Dimensions list in mm:
            box: [dx, dy, dz]
            cylinder: [diameter, depth] or [dx, dy, dz]
            sphere: [diameter] or [dx, dy, dz]
            cone: [diameter, depth]
            torus: [major_diameter, minor_diameter]
        location_mm: Target centroid/base coordinates [x, y, z] in mm. Defaults to [0, 0, 0].
        rotation_deg: Euler rotation angles in degrees [rx, ry, rz].
        align_z0: If True, shifts object so its bottom face rests on location_mm[2] (build plate).

    Returns:
        Dict with status, object_name, dimensions_mm, and bounds.
    """
    try:
        import bpy
        import mathutils
    except ImportError:
        return {"success": False, "error": "bpy module is not available."}

    from blender_core.mcp.context_guard import safe_context_override

    if not dimensions_mm or any(float(d) <= 0 for d in dimensions_mm):
        return {"success": False, "error": "All dimensions must be positive numbers."}

    shape_lower = shape.lower().strip()
    loc_mm = location_mm or [0.0, 0.0, 0.0]
    rot_deg = rotation_deg or [0.0, 0.0, 0.0]
    factor = _get_scene_factor(bpy)

    # Convert to Blender internal coordinates
    loc_bu = [float(x) * factor for x in loc_mm]
    rot_rad = [math.radians(float(r)) for r in rot_deg]

    with safe_context_override(bpy, "VIEW_3D", mode="OBJECT"):
        if shape_lower == "box":
            dx, dy, dz = [float(x) * factor for x in (dimensions_mm[:3] if len(dimensions_mm) >= 3 else [10, 10, 10])]
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
            obj = bpy.context.active_object
            obj.scale = (dx, dy, dz)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

        elif shape_lower == "cylinder":
            if len(dimensions_mm) >= 2:
                dia, depth = float(dimensions_mm[0]) * factor, float(dimensions_mm[1]) * factor
            else:
                dia, depth = 10.0 * factor, 10.0 * factor
            bpy.ops.mesh.primitive_cylinder_add(radius=dia / 2.0, depth=depth, vertices=64, location=(0, 0, 0))
            obj = bpy.context.active_object

        elif shape_lower == "sphere":
            dia = float(dimensions_mm[0]) * factor if dimensions_mm else 10.0 * factor
            bpy.ops.mesh.primitive_uv_sphere_add(radius=dia / 2.0, segments=64, ring_count=32, location=(0, 0, 0))
            obj = bpy.context.active_object

        elif shape_lower == "cone":
            dia = float(dimensions_mm[0]) * factor if dimensions_mm else 10.0 * factor
            depth = float(dimensions_mm[1]) * factor if len(dimensions_mm) > 1 else dia
            bpy.ops.mesh.primitive_cone_add(radius1=dia / 2.0, depth=depth, vertices=64, location=(0, 0, 0))
            obj = bpy.context.active_object

        elif shape_lower == "torus":
            major_dia = float(dimensions_mm[0]) * factor if dimensions_mm else 20.0 * factor
            minor_dia = float(dimensions_mm[1]) * factor if len(dimensions_mm) > 1 else 5.0 * factor
            major_r = major_dia / 2.0
            minor_r = minor_dia / 2.0
            if minor_r >= major_r:
                return {"success": False, "error": "Torus minor_diameter must be less than major_diameter."}
            bpy.ops.mesh.primitive_torus_add(
                major_radius=major_r, minor_radius=minor_r,
                major_segments=64, minor_segments=32, location=(0, 0, 0)
            )
            obj = bpy.context.active_object

        else:
            return {"success": False, "error": f"Unsupported CAD primitive shape: '{shape}'"}

        obj.name = name
        if obj.data:
            obj.data.name = f"{obj.name}_mesh"

        # 1. Apply rotation and scale at origin
        obj.rotation_euler = rot_rad
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.context.view_layer.update()

        # 2. Shift bottom face to 0 if align_z0 is True
        if align_z0:
            local_min_z = min(corner[2] for corner in obj.bound_box)
            obj.location.z = -local_min_z
            bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

        # 3. Position object at requested location
        obj.location = (loc_bu[0], loc_bu[1], loc_bu[2])
        bpy.context.view_layer.update()

        mm_factor = 1.0 / factor
        extents_mm = [round(float(corner) * mm_factor, 2) for corner in obj.dimensions]

        return {
            "success": True,
            "object_name": obj.name,
            "shape": shape_lower,
            "dimensions_mm": extents_mm,
            "location_mm": loc_mm,
            "rests_on_z_zero": align_z0 and abs(loc_mm[2]) < 1e-4,
        }


def cad_boolean(
    target_name: str,
    tool_name: str,
    operation: str = "DIFFERENCE",
    solver: str = "EXACT",
    delete_tool: bool = True,
) -> Dict[str, Any]:
    """Applies a boolean operation between target and tool mesh objects.

    Args:
        target_name: Name of the primary object receiving the operation.
        tool_name: Name of the tool/cutter object.
        operation: 'DIFFERENCE', 'UNION', or 'INTERSECT'.
        solver: 'EXACT' (default, higher precision) or 'FAST'.
        delete_tool: Whether to delete the tool object after applying.

    Returns:
        Dict with success status and operation details.
    """
    try:
        import bpy
    except ImportError:
        return {"success": False, "error": "bpy module is not available."}

    from blender_core.mcp.context_guard import safe_context_override

    target = bpy.data.objects.get(target_name)
    tool = bpy.data.objects.get(tool_name)

    if not target:
        return {"success": False, "error": f"Target object '{target_name}' not found."}
    if not tool:
        return {"success": False, "error": f"Tool object '{tool_name}' not found."}
    if target == tool:
        return {"success": False, "error": "Target and tool cannot be the same object."}
    if target.type != "MESH" or tool.type != "MESH":
        return {"success": False, "error": "Both target and tool must be MESH objects."}

    op_upper = operation.upper().strip()
    if op_upper not in ("DIFFERENCE", "UNION", "INTERSECT"):
        return {"success": False, "error": f"Invalid boolean operation '{operation}'."}

    resolved_solver = solver.upper() if solver.upper() in ("EXACT", "FAST") else "EXACT"

    with safe_context_override(bpy, "VIEW_3D", active_object=target, mode="OBJECT"):
        bpy.ops.object.select_all(action="DESELECT")
        target.select_set(True)
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        target.select_set(False)

        tool.select_set(True)
        bpy.context.view_layer.objects.active = tool
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        tool.select_set(False)

        # Add and configure modifier on target
        target.select_set(True)
        bpy.context.view_layer.objects.active = target
        mod = target.modifiers.new(name="CAD_Boolean", type="BOOLEAN")
        mod.operation = op_upper
        mod.object = tool
        mod.solver = resolved_solver

        # Apply modifier
        bpy.ops.object.modifier_apply(modifier=mod.name)

        # Delete tool object if requested
        if delete_tool:
            mesh_data = tool.data
            bpy.data.objects.remove(tool, do_unlink=True)
            if mesh_data and mesh_data.users == 0:
                bpy.data.meshes.remove(mesh_data)

        # Recalculate normals on target
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.update()

        return {
            "success": True,
            "target_name": target_name,
            "operation": op_upper,
            "solver": resolved_solver,
            "tool_deleted": delete_tool,
        }


def cad_hole(
    target_name: str,
    location_mm: List[float],
    axis: str = "Z",
    diameter_mm: float = 5.0,
    depth_mm: float = 20.0,
    counterbore_diameter_mm: Optional[float] = None,
    counterbore_depth_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """Cuts a through-hole or counterbored screw hole into target object.

    Args:
        target_name: Object to cut hole into.
        location_mm: [x, y, z] center of the hole entry in mm.
        axis: Cylinder alignment axis: 'X', 'Y', or 'Z' (default 'Z').
        diameter_mm: Hole bore diameter in mm.
        depth_mm: Hole depth in mm.
        counterbore_diameter_mm: Optional wider diameter for screw head recess.
        counterbore_depth_mm: Optional depth for counterbore recess.
    """
    try:
        import bpy
    except ImportError:
        return {"success": False, "error": "bpy module is not available."}

    axis_upper = axis.upper().strip()
    if axis_upper not in ("X", "Y", "Z", "-X", "-Y", "-Z"):
        return {"success": False, "error": f"Invalid hole axis: '{axis}'. Expected X, Y, or Z."}

    loc_in = [float(x) for x in (location_mm or [0.0, 0.0, 0.0])]
    overcut = 0.05  # slight outward overcut to avoid coplanar face artifacts

    # Center shift vector so the cylinder's entry surface aligns with location_mm
    rot_deg = [0.0, 0.0, 0.0]
    total_depth = depth_mm + overcut
    bore_loc = list(loc_in)

    if axis_upper in ("Z", "+Z"):
        rot_deg = [0.0, 0.0, 0.0]
        bore_loc[2] -= (depth_mm / 2.0 - overcut / 2.0)
    elif axis_upper == "-Z":
        rot_deg = [0.0, 0.0, 0.0]
        bore_loc[2] += (depth_mm / 2.0 - overcut / 2.0)
    elif axis_upper in ("Y", "+Y"):
        rot_deg = [90.0, 0.0, 0.0]
        bore_loc[1] -= (depth_mm / 2.0 - overcut / 2.0)
    elif axis_upper == "-Y":
        rot_deg = [90.0, 0.0, 0.0]
        bore_loc[1] += (depth_mm / 2.0 - overcut / 2.0)
    elif axis_upper in ("X", "+X"):
        rot_deg = [0.0, 90.0, 0.0]
        bore_loc[0] -= (depth_mm / 2.0 - overcut / 2.0)
    elif axis_upper == "-X":
        rot_deg = [0.0, 90.0, 0.0]
        bore_loc[0] += (depth_mm / 2.0 - overcut / 2.0)

    cutter_name = f"_temp_cutter_bore_{uuid.uuid4().hex[:8]}"
    res = cad_primitive_add(
        shape="cylinder",
        name=cutter_name,
        dimensions_mm=[diameter_mm, total_depth],
        location_mm=bore_loc,
        rotation_deg=rot_deg,
        align_z0=False,
    )
    if not res["success"]:
        return res

    bool_res = cad_boolean(target_name, cutter_name, operation="DIFFERENCE", delete_tool=True)
    if not bool_res["success"]:
        if cutter_obj := bpy.data.objects.get(cutter_name):
            bpy.data.objects.remove(cutter_obj, do_unlink=True)
        return bool_res

    has_cb = False
    if counterbore_diameter_mm and counterbore_depth_mm:
        cb_total_depth = float(counterbore_depth_mm) + overcut
        cb_loc = list(loc_in)
        if axis_upper in ("Z", "+Z"):
            cb_loc[2] -= (counterbore_depth_mm / 2.0 - overcut / 2.0)
        elif axis_upper == "-Z":
            cb_loc[2] += (counterbore_depth_mm / 2.0 - overcut / 2.0)
        elif axis_upper in ("Y", "+Y"):
            cb_loc[1] -= (counterbore_depth_mm / 2.0 - overcut / 2.0)
        elif axis_upper == "-Y":
            cb_loc[1] += (counterbore_depth_mm / 2.0 - overcut / 2.0)
        elif axis_upper in ("X", "+X"):
            cb_loc[0] -= (counterbore_depth_mm / 2.0 - overcut / 2.0)
        elif axis_upper == "-X":
            cb_loc[0] += (counterbore_depth_mm / 2.0 - overcut / 2.0)

        cb_name = f"_temp_cutter_cb_{uuid.uuid4().hex[:8]}"
        cb_res = cad_primitive_add(
            shape="cylinder",
            name=cb_name,
            dimensions_mm=[float(counterbore_diameter_mm), cb_total_depth],
            location_mm=cb_loc,
            rotation_deg=rot_deg,
            align_z0=False,
        )
        if cb_res["success"]:
            cb_bool_res = cad_boolean(target_name, cb_name, operation="DIFFERENCE", delete_tool=True)
            has_cb = cb_bool_res.get("success", False)
            if not has_cb:
                if cb_obj := bpy.data.objects.get(cb_name):
                    bpy.data.objects.remove(cb_obj, do_unlink=True)

    return {
        "success": True,
        "target_name": target_name,
        "location_mm": location_mm,
        "axis": axis_upper,
        "diameter_mm": diameter_mm,
        "depth_mm": depth_mm,
        "has_counterbore": bool(counterbore_diameter_mm and counterbore_depth_mm),
    }


def cad_fillet_chamfer(
    target_name: str,
    edge_filter: str = "VERTICAL",
    radius_mm: float = 2.0,
    mode: str = "FILLET",
    segments: int = 4,
) -> Dict[str, Any]:
    """Applies a fillet or chamfer to edges selected by semantic geometric properties.

    Eliminates fragile vertex/edge index guessing.

    Args:
        target_name: Name of target object.
        edge_filter:
            'VERTICAL' - Edges parallel to Z-axis (|z| > 0.9)
            'HORIZONTAL' - Edges in XY plane (|z| < 0.1)
            'Z_MAX' - Horizontal edges on the top surface
            'Z_MIN' - Horizontal edges on the bottom surface
            'ALL' - All sharp edges (dihedral angle > 30 deg)
        radius_mm: Fillet radius or chamfer offset in mm.
        mode: 'FILLET' or 'CHAMFER'.
        segments: Number of bevel segments (default 4).
    """
    try:
        import bpy
        import bmesh
    except ImportError:
        return {"success": False, "error": "bpy/bmesh is not available."}

    from blender_core.mcp.context_guard import safe_context_override

    target = bpy.data.objects.get(target_name)
    if not target or target.type != "MESH":
        return {"success": False, "error": f"Target object '{target_name}' is not a valid mesh."}

    factor = _get_scene_factor(bpy)
    offset_bu = float(radius_mm) * factor
    filter_upper = edge_filter.upper().strip()
    mode_upper = mode.upper().strip()

    with safe_context_override(bpy, "VIEW_3D", active_object=target, mode="OBJECT"):
        bpy.ops.object.select_all(action="DESELECT")
        target.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        bm = bmesh.new()
        bm.from_mesh(target.data)
        bm.edges.ensure_lookup_table()
        bm.verts.ensure_lookup_table()

        if len(bm.edges) == 0:
            bm.free()
            return {"success": False, "error": f"Object '{target_name}' has 0 edges."}

        # Calculate Z bounds
        z_coords = [v.co.z for v in bm.verts]
        max_z = max(z_coords)
        min_z = min(z_coords)
        z_tol = 1e-4

        selected_edges = []
        for e in bm.edges:
            v1, v2 = e.verts[0].co, e.verts[1].co
            diff = v2 - v1
            if diff.length < 1e-6:
                continue
            edge_vec = diff.normalized()
            dz = abs(edge_vec.z)
            mid_z = (v1.z + v2.z) / 2.0

            if filter_upper == "VERTICAL":
                if dz > 0.9:
                    selected_edges.append(e)
            elif filter_upper == "HORIZONTAL":
                if dz < 0.1:
                    selected_edges.append(e)
            elif filter_upper == "Z_MAX":
                if dz < 0.1 and abs(mid_z - max_z) < z_tol:
                    selected_edges.append(e)
            elif filter_upper == "Z_MIN":
                if dz < 0.1 and abs(mid_z - min_z) < z_tol:
                    selected_edges.append(e)
            elif filter_upper == "ALL":
                # Check dihedral angle between connected faces
                if len(e.link_faces) == 2:
                    n1 = e.link_faces[0].normal
                    n2 = e.link_faces[1].normal
                    angle = n1.angle(n2, 0.0)
                    if math.degrees(angle) > 25.0:
                        selected_edges.append(e)
            else:
                bm.free()
                return {"success": False, "error": f"Unsupported edge filter '{edge_filter}'."}

        if not selected_edges:
            bm.free()
            return {
                "success": True,
                "target_name": target_name,
                "affected_edges": 0,
                "message": f"No edges matched filter '{filter_upper}'.",
            }

        # Apply bevel operator in bmesh
        res = bmesh.ops.bevel(
            bm,
            geom=selected_edges,
            offset=offset_bu,
            segments=segments if mode_upper == "FILLET" else 1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )

        bm.to_mesh(target.data)
        bm.free()
        target.data.update()
        bpy.context.view_layer.update()

        return {
            "success": True,
            "target_name": target_name,
            "mode": mode_upper,
            "radius_mm": radius_mm,
            "edge_filter": filter_upper,
            "affected_edges": len(selected_edges),
        }


def cad_align(
    source_name: str,
    target_name: str,
    mode: str = "CENTER_XY",
) -> Dict[str, Any]:
    """Snaps or aligns source object relative to target object in world coordinates.

    Args:
        source_name: Object to move.
        target_name: Reference anchor object.
        mode:
            'CENTER_XY' - Centers source over target in X and Y
            'STACK_ON_TOP' - Places bottom of source flush with top of target
            'FLUSH_BOTTOM' - Aligns bottom surfaces in Z
    """
    try:
        import bpy
    except ImportError:
        return {"success": False, "error": "bpy module is not available."}

    source = bpy.data.objects.get(source_name)
    target = bpy.data.objects.get(target_name)

    if not source or not target:
        return {"success": False, "error": "Source or target object not found."}

    bpy.context.view_layer.update()
    factor = _get_scene_factor(bpy)

    # Compute bounding boxes in world space
    def get_world_bounds(obj):
        corners = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
        min_c = [min(c[i] for c in corners) for i in range(3)]
        max_c = [max(c[i] for c in corners) for i in range(3)]
        return min_c, max_c

    import mathutils
    s_min, s_max = get_world_bounds(source)
    t_min, t_max = get_world_bounds(target)

    s_center = [(s_min[i] + s_max[i]) / 2.0 for i in range(3)]
    t_center = [(t_min[i] + t_max[i]) / 2.0 for i in range(3)]

    mode_upper = mode.upper().strip()
    shift = [0.0, 0.0, 0.0]

    if mode_upper == "CENTER_XY":
        shift[0] = t_center[0] - s_center[0]
        shift[1] = t_center[1] - s_center[1]
    elif mode_upper == "STACK_ON_TOP":
        shift[0] = t_center[0] - s_center[0]
        shift[1] = t_center[1] - s_center[1]
        shift[2] = t_max[2] - s_min[2]
    elif mode_upper == "FLUSH_BOTTOM":
        shift[2] = t_min[2] - s_min[2]
    else:
        return {"success": False, "error": f"Unsupported align mode: '{mode}'"}

    shift_vec = mathutils.Vector(shift)
    if getattr(source, "parent", None):
        source.matrix_world.translation += shift_vec
    else:
        source.location.x += shift[0]
        source.location.y += shift[1]
        source.location.z += shift[2]

    bpy.context.view_layer.update()
    mm_factor = 1.0 / factor
    new_loc_mm = [round(float(source.location[i]) * mm_factor, 2) for i in range(3)]

    return {
        "success": True,
        "source_name": source_name,
        "target_name": target_name,
        "mode": mode_upper,
        "new_location_mm": new_loc_mm,
    }

