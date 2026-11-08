"""Zero-configuration multi-view visual inspector for Blender scenes and CAD parts.

Renders a 4-panel orthographic/isometric contact sheet (Front, Right, Top, Isometric)
using Blender's high-speed Workbench engine in < 500ms, returning the composite image
as both a saved PNG file and a base64 payload for multimodal AI agents.
"""

from __future__ import annotations

import base64
import math
import os
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


def _calculate_scene_bounds(bpy_module: Any, target_objects: List[Any]) -> Tuple[np.ndarray, np.ndarray, float]:
    """Calculates combined world-space bounding box min, max, and bounding dimension."""
    min_coords = np.array([float("inf"), float("inf"), float("inf")], dtype=np.float64)
    max_coords = np.array([float("-inf"), float("-inf"), float("-inf")], dtype=np.float64)

    found_verts = False
    for obj in target_objects:
        if obj.type != "MESH" or not obj.data:
            continue
        matrix = np.array(obj.matrix_world, dtype=np.float64)
        for corner in obj.bound_box:
            # corner is in local coords
            vec = np.append(corner, 1.0)
            world_pt = (matrix @ vec)[:3]
            min_coords = np.minimum(min_coords, world_pt)
            max_coords = np.maximum(max_coords, world_pt)
            found_verts = True

    if not found_verts:
        # Default unit box centered on origin
        return np.array([-1.0, -1.0, -1.0]), np.array([1.0, 1.0, 1.0]), 2.0

    extents = max_coords - min_coords
    max_dim = float(max(np.max(extents), 0.01))
    return min_coords, max_coords, max_dim


def render_multiview_sheet(
    object_name: Optional[str] = None,
    resolution: int = 512,
    wireframe: bool = True,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Renders a 2x2 multi-view contact sheet (Front, Right, Top, Isometric) in Blender.

    Args:
        object_name: Optional target object name. If None, frames all visible meshes.
        resolution: Overall image width and height in pixels (default 512).
        wireframe: Whether to overlay wireframe lines on solid shaded geometry.
        output_path: Optional file path to write composite PNG. If None, uses tempfile.

    Returns:
        Dict with success, image_path, base64_png, resolution, views, and bounding_box.
    """
    try:
        import bpy
        import mathutils
    except ImportError:
        return {
            "success": False,
            "error": "bpy module is not available in the current environment.",
            "image_path": "",
            "base64_png": "",
        }

    scene = bpy.context.scene
    bpy.context.view_layer.update()

    # Identify target objects
    if object_name:
        target_obj = bpy.data.objects.get(object_name)
        if not target_obj:
            return {
                "success": False,
                "error": f"Object '{object_name}' not found in Blender scene.",
                "image_path": "",
                "base64_png": "",
            }
        target_objects = [target_obj]
    else:
        target_objects = [obj for obj in scene.objects if obj.type == "MESH" and not obj.hide_render]

    if not target_objects:
        return {
            "success": False,
            "error": "No renderable mesh objects found in scene.",
            "image_path": "",
            "base64_png": "",
        }

    min_pt, max_pt, max_dim = _calculate_scene_bounds(bpy, target_objects)
    center = (min_pt + max_pt) / 2.0
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])

    # Store original scene render settings to restore after inspection
    orig_engine = scene.render.engine
    orig_res_x = scene.render.resolution_x
    orig_res_y = scene.render.resolution_y
    orig_res_pct = scene.render.resolution_percentage
    orig_file_format = scene.render.image_settings.file_format
    orig_cam = scene.camera
    orig_filepath = scene.render.filepath

    # Configure Workbench render engine for ultra-fast headless capture
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    clamped_res = min(max(int(resolution), 128), 1024)
    sub_res = max(clamped_res // 2, 64)
    scene.render.resolution_x = sub_res
    scene.render.resolution_y = sub_res

    # Enable cavity shading and optional wireframe
    if hasattr(scene, "display") and hasattr(scene.display, "shading"):
        try:
            scene.display.shading.type = "SOLID"
            if hasattr(scene.display.shading, "show_cavity"):
                scene.display.shading.show_cavity = True
        except Exception:
            pass

    # For wireframe display in render, toggle obj.show_wire on target objects
    wire_toggled_objs = []
    if wireframe:
        for obj in target_objects:
            if hasattr(obj, "show_wire") and not obj.show_wire:
                obj.show_wire = True
                wire_toggled_objs.append(obj)

    # Create temporary inspection camera
    cam_data = bpy.data.cameras.new("Inspector_Camera_Data")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max_dim * 1.35  # 35% margin around object bounds
    cam_data.clip_start = max(max_dim * 0.01, 0.01)
    cam_data.clip_end = max(max_dim * 10.0, 1000.0)
    cam_obj = bpy.data.objects.new("Inspector_Camera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Define 4 camera view setups: (name, location, rotation_euler)
    # Distance from center
    dist = max_dim * 3.0
    view_setups = [
        # 1. Front (looking from -Y toward origin):
        ("Front", (cx, cy - dist, cz), (math.radians(90), 0.0, 0.0)),
        # 2. Right (looking from +X toward origin):
        ("Right", (cx + dist, cy, cz), (math.radians(90), 0.0, math.radians(90))),
        # 3. Top (looking from +Z toward origin):
        ("Top", (cx, cy, cz + dist), (0.0, 0.0, 0.0)),
        # 4. Isometric (corner view looking toward center):
        (
            "Isometric",
            (cx + dist * 0.7, cy - dist * 0.7, cz + dist * 0.7),
            (math.radians(54.736), 0.0, math.radians(45.0)),
        ),
    ]

    temp_files = []
    sub_images = []

    try:
        # Render each view
        for idx, (view_name, loc, rot) in enumerate(view_setups):
            cam_obj.location = loc
            cam_obj.rotation_euler = rot
            bpy.context.view_layer.update()

            tpath = os.path.join(tempfile.gettempdir(), f"insp_view_{idx}_{os.getpid()}.png")
            scene.render.filepath = tpath
            bpy.ops.render.render(write_still=True)
            temp_files.append(tpath)

            # Load into Blender image datablock to read pixel data
            bimg = bpy.data.images.load(tpath)
            pix_arr = np.empty((sub_res, sub_res, 4), dtype=np.float32)
            bimg.pixels.foreach_get(pix_arr.ravel())
            sub_images.append(pix_arr)
            bpy.data.images.remove(bimg)

        # Composite the 4 views into a 2x2 grid (resolution x resolution x 4)
        # Quadrant layout:
        # Top-Left: Front (view 0)      | Top-Right: Right (view 1)
        # Bottom-Left: Top (view 2)     | Bottom-Right: Isometric (view 3)
        # Note: In Blender image coordinate space, row 0 is the bottom, row H is the top.
        composite = np.zeros((sub_res * 2, sub_res * 2, 4), dtype=np.float32)

        # Bottom row (y: 0 -> sub_res):
        composite[0:sub_res, 0:sub_res] = sub_images[2]        # Bottom-Left: Top view
        composite[0:sub_res, sub_res:sub_res*2] = sub_images[3] # Bottom-Right: Isometric view

        # Top row (y: sub_res -> sub_res*2):
        composite[sub_res:sub_res*2, 0:sub_res] = sub_images[0]        # Top-Left: Front view
        composite[sub_res:sub_res*2, sub_res:sub_res*2] = sub_images[1] # Top-Right: Right view

        # Save composite image
        if not output_path:
            output_path = os.path.join(tempfile.gettempdir(), f"blender_inspect_{os.getpid()}.png")

        comp_bimg = bpy.data.images.new("Inspector_Composite", width=sub_res * 2, height=sub_res * 2)
        comp_bimg.pixels.foreach_set(composite.ravel())
        comp_bimg.filepath_raw = str(output_path)
        comp_bimg.file_format = "PNG"
        comp_bimg.save()
        bpy.data.images.remove(comp_bimg)

        # Read back as base64
        with open(output_path, "rb") as f:
            encoded_png = base64.b64encode(f.read()).decode("utf-8")

        scale_factor = getattr(scene.unit_settings, "scale_length", 1.0) * 1000.0
        extents_mm = [round(float(x) * scale_factor, 2) for x in (max_pt - min_pt)]

        return {
            "success": True,
            "image_path": str(output_path),
            "base64_png": encoded_png,
            "resolution": sub_res * 2,
            "views": [
                "Top-Left: Front",
                "Top-Right: Right",
                "Bottom-Left: Top",
                "Bottom-Right: Isometric"
            ],
            "bounding_box_mm": extents_mm,
            "target_object": object_name or "All Visible Meshes",
        }

    finally:
        # Restore wireframe flag on modified objects
        for obj in wire_toggled_objs:
            try:
                obj.show_wire = False
            except Exception:
                pass

        # Clean up temporary camera object and data
        if cam_obj.name in scene.collection.objects:
            scene.collection.objects.unlink(cam_obj)
        bpy.data.objects.remove(cam_obj, do_unlink=True)
        bpy.data.cameras.remove(cam_data, do_unlink=True)

        # Clean up temporary view files
        for tf in temp_files:
            try:
                if os.path.exists(tf):
                    os.remove(tf)
            except OSError:
                pass

        # Restore original scene settings
        scene.render.engine = orig_engine
        scene.render.resolution_x = orig_res_x
        scene.render.resolution_y = orig_res_y
        scene.render.resolution_percentage = orig_res_pct
        scene.render.image_settings.file_format = orig_file_format
        scene.camera = orig_cam
        scene.render.filepath = orig_filepath
