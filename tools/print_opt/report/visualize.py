"""3D Print Optimization Visualizer & Render Engine.

Generates high-resolution 3D inspection renders of input models and
transparent color-coded zone overlays using Blender MCP or matplotlib.
"""

import os
import json
import subprocess
from typing import Dict, Any, List, Optional
import numpy as np
import trimesh


# Zone color mapping for visual inspection
ZONE_COLORS = {
    "fastener": [1.0, 0.2, 0.2, 0.45],       # Red (High Stress / Fastener)
    "neck": [1.0, 0.5, 0.0, 0.45],           # Orange (Bottleneck Neck)
    "stress_riser": [1.0, 0.3, 0.3, 0.40],   # Light Red (Stress Riser)
    "bulk_interior": [0.1, 0.8, 0.3, 0.35],  # Green (Lightened Core)
    "bearing_surface": [0.0, 0.5, 1.0, 0.40],# Blue (Mating Flat)
    "thin_wall": [0.7, 0.2, 0.9, 0.40],      # Purple (Thin Wall)
    "overhang": [1.0, 0.9, 0.1, 0.40],       # Yellow (Overhang)
}


def generate_visual_renders(
    mesh_path: str,
    output_dir: str,
    zones: Optional[List[Dict[str, Any]]] = None,
    object_name: str = "model"
) -> Dict[str, str]:
    """Renders 3D diagnostic overview and zone overlay images.

    :param mesh_path: Path to input STL or 3MF model
    :param output_dir: Destination directory for render image files
    :param zones: List of segmented zone definitions with bounds & centers
    :param object_name: Name of the part
    :return: Dict mapping render IDs to absolute image filepaths
    """
    os.makedirs(output_dir, exist_ok=True)
    zones = zones or []

    overview_img = os.path.join(output_dir, "render_overview.png")
    zones_img = os.path.join(output_dir, "render_zones_overlay.png")

    # Try Blender rendering first
    blender_success = _render_with_blender(
        mesh_path=mesh_path,
        overview_path=overview_img,
        zones_path=zones_img,
        zones=zones
    )

    if not blender_success:
        # Fallback to matplotlib 3D render
        _render_with_matplotlib(mesh_path, overview_img, zones_img, zones)

    return {
        "overview_render": os.path.abspath(overview_img) if os.path.exists(overview_img) else "",
        "zones_overlay_render": os.path.abspath(zones_img) if os.path.exists(zones_img) else ""
    }


def _render_with_blender(
    mesh_path: str,
    overview_path: str,
    zones_path: str,
    zones: List[Dict[str, Any]]
) -> bool:
    """Executes a Blender Python script to render studio-quality images."""
    script = f"""
import bpy
import math
import os
import json
import mathutils

# Clear existing objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create collection
col = bpy.data.collections.new("PrintOpt")
bpy.context.scene.collection.children.link(col)

# Import Mesh
mesh_path = "{mesh_path}"
if mesh_path.endswith('.stl'):
    bpy.ops.wm.stl_import(filepath=mesh_path)
elif mesh_path.endswith('.obj'):
    bpy.ops.wm.obj_import(filepath=mesh_path)
elif mesh_path.endswith('.3mf'):
    try:
        bpy.ops.import_mesh.bambu_3mf(filepath=mesh_path)
    except Exception:
        bpy.ops.wm.stl_import(filepath=mesh_path)

imported_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
if not imported_objs:
    import sys
    sys.exit(1)

main_obj = imported_objs[0]
main_obj.name = "TargetPart"

dim = main_obj.dimensions
max_dim = max(dim.x, dim.y, dim.z, 1.0)

# Set base part material (Clean matte grey-blue aesthetic)
mat_base = bpy.data.materials.new(name="BasePartMat")
mat_base.use_nodes = True
bsdf = mat_base.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.28, 0.45, 0.65, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
main_obj.data.materials.append(mat_base)

# Key light
light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
light_data.energy = 150.0 * (max_dim / 100.0)**2
light_data.size = max_dim * 1.5
light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
bpy.context.scene.collection.objects.link(light_obj)
light_obj.location = (dim.x * 1.5, -dim.y * 1.8, dim.z * 2.2)

# Fill light
fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_data.energy = 80.0 * (max_dim / 100.0)**2
fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_data)
bpy.context.scene.collection.objects.link(fill_obj)
fill_obj.location = (-dim.x * 1.5, dim.y * 1.2, dim.z * 1.5)

# Camera Setup
cam_data = bpy.data.cameras.new(name="Camera")
cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_dist = max_dim * 2.2
cam_obj.location = (cam_dist * 0.7, -cam_dist * 0.8, cam_dist * 0.6)
direction = mathutils.Vector((0, 0, dim.z*0.3)) - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.film_transparent = True

# 1. Render Overview
scene.render.filepath = "{overview_path}"
bpy.ops.render.render(write_still=True)

# 2. Add Transparent Zone Overlays
zones_data = {json.dumps(zones)}
for i, zone in enumerate(zones_data):
    z_type = zone.get("type", "general")
    center = zone.get("center", [0, 0, 0])
    bounds = zone.get("bounds", {{}})
    extents = bounds.get("extents", [10, 10, 10])
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    box_obj = bpy.context.active_object
    box_obj.name = f"ZoneVolume_{{i}}_{{z_type}}"
    box_obj.scale = (extents[0], extents[1], extents[2])
    
    z_mat = bpy.data.materials.new(name=f"ZoneMat_{{i}}")
    z_mat.use_nodes = True
    z_bsdf = z_mat.node_tree.nodes.get("Principled BSDF")
    if z_bsdf:
        if z_type in ["fastener", "neck", "stress_riser"]:
            z_bsdf.inputs["Base Color"].default_value = (0.95, 0.2, 0.2, 0.45)
        elif z_type == "bulk_interior":
            z_bsdf.inputs["Base Color"].default_value = (0.2, 0.85, 0.3, 0.4)
        elif z_type == "bearing_surface":
            z_bsdf.inputs["Base Color"].default_value = (0.1, 0.5, 0.95, 0.4)
        else:
            z_bsdf.inputs["Base Color"].default_value = (0.8, 0.3, 0.8, 0.4)
            
        z_bsdf.inputs["Roughness"].default_value = 0.1
        if "Transmission Weight" in z_bsdf.inputs:
            z_bsdf.inputs["Transmission Weight"].default_value = 0.7
        elif "Transmission" in z_bsdf.inputs:
            z_bsdf.inputs["Transmission"].default_value = 0.7
            
    box_obj.data.materials.append(z_mat)

# 2. Render Zones Overlay
scene.render.filepath = "{zones_path}"
bpy.ops.render.render(write_still=True)
"""
    script_file = os.path.join(os.path.dirname(overview_path), "blender_render_script.py")
    with open(script_file, "w") as f:
        f.write(script)

    blender_bin = "/Applications/Blender.app/Contents/MacOS/Blender"
    if not os.path.exists(blender_bin):
        blender_bin = "blender"

    try:
        cmd = [blender_bin, "--background", "--python", script_file]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return os.path.exists(overview_path) and os.path.exists(zones_path)
    except Exception:
        return False
    finally:
        if os.path.exists(script_file):
            os.remove(script_file)


def _render_with_matplotlib(
    mesh_path: str,
    overview_path: str,
    zones_path: str,
    zones: List[Dict[str, Any]]
):
    """Fallback 3D rendering engine using matplotlib."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection

        mesh = trimesh.load(mesh_path, force="mesh")
        
        faces = mesh.faces
        if len(faces) > 4000:
            step = len(faces) // 4000
            faces = faces[::step]
        
        triangles = mesh.vertices[faces]

        # 1. Overview Figure
        fig = plt.figure(figsize=(10, 7), dpi=150)
        ax = fig.add_subplot(111, projection='3d')
        ax.set_facecolor('#1e1e24')
        fig.patch.set_facecolor('#1e1e24')

        mesh_col = Poly3DCollection(triangles, alpha=0.9, edgecolor='#2b4c6f', linewidth=0.2)
        mesh_col.set_facecolor('#4a7bb0')
        ax.add_collection3d(mesh_col)

        ext = mesh.extents
        mid = (mesh.bounds[0] + mesh.bounds[1]) / 2.0
        max_range = float(np.max(ext)) / 2.0

        ax.set_xlim(mid[0] - max_range, mid[0] + max_range)
        ax.set_ylim(mid[1] - max_range, mid[1] + max_range)
        ax.set_zlim(mid[2] - max_range, mid[2] + max_range)
        ax.view_init(elev=28, azim=45)
        ax.axis('off')
        plt.title("3D Part Diagnostic Overview", color='#e0e0e0', fontsize=14, pad=12)
        plt.tight_layout()
        plt.savefig(overview_path, facecolor=fig.get_facecolor(), bbox_inches='tight')
        plt.close()

        # 2. Zones Overlay Figure
        fig2 = plt.figure(figsize=(10, 7), dpi=150)
        ax2 = fig2.add_subplot(111, projection='3d')
        ax2.set_facecolor('#1e1e24')
        fig2.patch.set_facecolor('#1e1e24')

        mesh_col2 = Poly3DCollection(triangles, alpha=0.35, edgecolor='#3b5c7f', linewidth=0.1)
        mesh_col2.set_facecolor('#3a5b80')
        ax2.add_collection3d(mesh_col2)

        for zone in zones:
            z_type = zone.get("type", "general")
            center = np.array(zone.get("center", [0, 0, 0]))
            bounds = zone.get("bounds", {})
            extents = np.array(bounds.get("extents", [10, 10, 10]))
            
            color = '#ff4136' if z_type in ['fastener', 'neck', 'stress_riser'] else ('#2ecc40' if z_type == 'bulk_interior' else '#0074d9')
            r = extents / 2.0
            for dx in [-r[0], r[0]]:
                for dy in [-r[1], r[1]]:
                    ax2.plot([center[0]+dx, center[0]+dx], [center[1]+dy, center[1]+dy], [center[2]-r[2], center[2]+r[2]], color=color, linewidth=1.5, alpha=0.85)
            for dx in [-r[0], r[0]]:
                for dz in [-r[2], r[2]]:
                    ax2.plot([center[0]+dx, center[0]+dx], [center[1]-r[1], center[1]+r[1]], [center[2]+dz, center[2]+dz], color=color, linewidth=1.5, alpha=0.85)
            for dy in [-r[1], r[1]]:
                for dz in [-r[2], r[2]]:
                    ax2.plot([center[0]-r[0], center[0]+r[0]], [center[1]+dy, center[1]+dy], [center[2]+dz, center[2]+dz], color=color, linewidth=1.5, alpha=0.85)

        ax2.set_xlim(mid[0] - max_range, mid[0] + max_range)
        ax2.set_ylim(mid[1] - max_range, mid[1] + max_range)
        ax2.set_zlim(mid[2] - max_range, mid[2] + max_range)
        ax2.view_init(elev=28, azim=45)
        ax2.axis('off')
        plt.title("Identified Optimization Zones & Reinforcement Map", color='#e0e0e0', fontsize=14, pad=12)
        plt.tight_layout()
        plt.savefig(zones_path, facecolor=fig2.get_facecolor(), bbox_inches='tight')
        plt.close()
    except Exception as e:
        print(f"Matplotlib render error: {e}")
