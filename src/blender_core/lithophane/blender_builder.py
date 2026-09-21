"""Blender-first scene construction, Random Walk SSS shader, lighting rig, and evidence rendering."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

from .filament_db import get_filament_profile
from .spec import FilamentProfile, LithophaneSpec


def build_lithophane_in_blender(
    vertices: np.ndarray,
    faces: np.ndarray,
    spec: LithophaneSpec,
    filament: Optional[FilamentProfile] = None,
    object_name: str = "LITHO_Relief",
    collection_name: str = "COLLECTION_LITHOPHANE",
) -> Any:
    """
    Imports the generated 2-manifold lithophane into the active Blender session.
    Configures metric units, creates a dedicated collection, and applies an
    illustrative Random Walk Subsurface Scattering material.
    """
    import bpy
    import bmesh

    if filament is None:
        filament = get_filament_profile(spec.filament_id)

    # 1. Ensure scene units are metric millimeters
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.001  # 1 BU = 1 mm
    bpy.context.scene.unit_settings.length_unit = "MILLIMETERS"

    # 2. Get or create collection
    collection = bpy.data.collections.get(collection_name)
    if collection is None:
        collection = bpy.data.collections.new(collection_name)
        bpy.context.scene.collection.children.link(collection)

    # 3. Create Mesh and Object
    mesh_data = bpy.data.meshes.new(f"{object_name}_Mesh")
    mesh_data.from_pydata(vertices.tolist(), [], faces.tolist())
    mesh_data.update(calc_edges=True)

    obj = bpy.data.objects.new(object_name, mesh_data)
    collection.objects.link(obj)

    # Recalculate consistent outward normals
    bm = bmesh.new()
    bm.from_mesh(mesh_data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_data)
    bm.free()

    # 4. Create and assign an illustrative SSS material. These values are not
    # optical calibration evidence for a printed filament spool.
    mat_name = f"MAT_Lithophane_{filament.filament_id}"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf is not None:
            # Base Color
            if "Base Color" in bsdf.inputs:
                bsdf.inputs["Base Color"].default_value = (0.96, 0.96, 0.96, 1.0)

            # Subsurface Scattering
            if hasattr(bsdf, "subsurface_method"):
                try:
                    bsdf.subsurface_method = "RANDOM_WALK_SKIN"
                except TypeError:
                    bsdf.subsurface_method = "RANDOM_WALK"

            if "Subsurface Weight" in bsdf.inputs:
                bsdf.inputs["Subsurface Weight"].default_value = 1.0
            elif "Subsurface" in bsdf.inputs:
                bsdf.inputs["Subsurface"].default_value = 1.0

            if "Subsurface Radius" in bsdf.inputs:
                # Warm scattering characteristics of white PLA
                bsdf.inputs["Subsurface Radius"].default_value = (0.85, 0.70, 0.55)

            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.0015

            if "Subsurface Anisotropy" in bsdf.inputs:
                bsdf.inputs["Subsurface Anisotropy"].default_value = 0.75

            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = filament.ior

            if "Roughness" in bsdf.inputs:
                bsdf.inputs["Roughness"].default_value = 0.35

    if not obj.data.materials:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat

    return obj


def setup_dual_lighting_and_render_evidence(
    obj: Any,
    spec: LithophaneSpec,
    output_dir: Path,
) -> Dict[str, str]:
    """
    Constructs an automated dual-mode camera and lighting rig:
    - Mode A: Key light at 45° grazing angle for physical relief surface inspection.
    - Mode B: Enclosed chamber with 6500K LED area light positioned behind the model.
    - Mode C: False-color AgX photometric heatmap render.

    Renders:
        evidence_relief.png
        evidence_backlit.png
        evidence_heatmap.png
    """
    import bpy
    import mathutils
    from .spec import ShapeType

    output_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene

    # Set render resolution
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 900
    scene.render.film_transparent = False

    # Get bounds
    bbox = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box] if hasattr(obj, "bound_box") else []
    center_x = spec.width_mm / 2.0 if spec.shape == ShapeType.FLAT else 0.0
    center_y = 0.0
    center_z = spec.height_mm / 2.0

    # Ensure camera exists
    cam_data = bpy.data.cameras.new("CAM_Evidence")
    cam_data.lens = 65.0
    cam_obj = bpy.data.objects.new("CAM_Evidence", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Position camera in front of the lithophane (+Y direction)
    cam_distance = max(spec.width_mm, spec.height_mm) * 1.8
    cam_obj.location = (center_x, cam_distance, center_z)
    cam_obj.rotation_euler = (math.radians(90), 0, math.radians(180))

    # 1. Front Relief Lighting Rig (Key + Fill)
    light_key_data = bpy.data.lights.new("LIGHT_Key_45", type="SUN")
    light_key_data.energy = 4.0
    light_key_obj = bpy.data.objects.new("LIGHT_Key_45", light_key_data)
    light_key_obj.rotation_euler = (math.radians(45), math.radians(30), math.radians(45))
    scene.collection.objects.link(light_key_obj)

    # Render Relief Evidence
    p_relief = output_dir / "evidence_relief.png"
    scene.render.filepath = str(p_relief)
    bpy.ops.render.render(write_still=True)

    # 2. Backlight LED Rig (Behind the model at -Y)
    light_key_data.energy = 0.0  # Turn off front key light
    light_led_data = bpy.data.lights.new("LIGHT_Backlight_LED", type="AREA")
    light_led_data.energy = 150.0
    light_led_data.size = max(spec.width_mm, spec.height_mm) * 1.2
    light_led_data.color = (1.0, 0.98, 0.95)  # 6500K warm white
    light_led_obj = bpy.data.objects.new("LIGHT_Backlight_LED", light_led_data)
    light_led_obj.location = (center_x, -cam_distance * 0.4, center_z)
    light_led_obj.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(light_led_obj)

    # Render Backlit Evidence
    p_backlit = output_dir / "evidence_backlit.png"
    scene.render.filepath = str(p_backlit)
    bpy.ops.render.render(write_still=True)

    # 3. False-Color Heatmap Render
    orig_view_transform = scene.view_settings.view_transform
    try:
        scene.view_settings.view_transform = "False Color"
    except Exception:
        pass  # If False Color is unavailable, retain standard

    p_heatmap = output_dir / "evidence_heatmap.png"
    scene.render.filepath = str(p_heatmap)
    bpy.ops.render.render(write_still=True)
    scene.view_settings.view_transform = orig_view_transform

    return {
        "evidence_relief": str(p_relief),
        "evidence_backlit": str(p_backlit),
        "evidence_heatmap": str(p_heatmap),
    }


def audit_lithophane_evaluated_geometry(obj: Any) -> Dict[str, Any]:
    """
    Audits evaluated geometry in-memory using bmesh:
    Validates G3 watertightness, non-manifold edges, degenerates, and positive signed volume.
    """
    import bmesh
    import bpy

    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        bm.normal_update()

        non_manifold = sum(not edge.is_manifold for edge in bm.edges)
        boundary = sum(edge.is_boundary for edge in bm.edges)
        inconsistent = sum(edge.is_manifold and not edge.is_contiguous for edge in bm.edges)
        degenerate = sum(face.calc_area() <= 1e-8 for face in bm.faces)
        volume = bm.calc_volume(signed=True)

        passed = bool(bm.faces) and (non_manifold == 0) and (boundary == 0) and (inconsistent == 0) and (degenerate == 0) and (volume > 0)

        coords = [v.co for v in bm.verts]
        dims = [
            max(c[i] for c in coords) - min(c[i] for c in coords)
            for i in range(3)
        ] if coords else [0, 0, 0]

        report = {
            "status": "PASS" if passed else "FAIL",
            "object_name": obj.name,
            "vertex_count": len(bm.verts),
            "face_count": len(bm.faces),
            "non_manifold_edges": non_manifold,
            "boundary_edges": boundary,
            "inconsistent_edges": inconsistent,
            "degenerate_faces": degenerate,
            "signed_volume_mm3": volume,
            "dimensions_mm": dims,
        }
        return report
    finally:
        bm.free()
        evaluated.to_mesh_clear()
