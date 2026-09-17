import bpy
import sys
import argparse
import os
import math

SUPPORTED_VIEWS = {"front", "top", "right"}

def setup_scene():
    """Clear all objects and materials in scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Ensure metric units
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 0.001 # 1 bu = 1 mm

def import_mesh(filepath: str):
    """Import STL mesh without scaling or transforms."""
    if not os.path.exists(filepath):
        sys.stderr.write(f"STL mesh not found: {filepath}\n")
        sys.exit(1)
        
    bpy.ops.wm.stl_import(filepath=filepath)
    selected = bpy.context.selected_objects
    if not selected:
        sys.stderr.write("No objects imported from STL.\n")
        sys.exit(1)
    obj = selected[0]
    
    # Ensure zero origin transform
    obj.location = (0, 0, 0)
    obj.rotation_euler = (0, 0, 0)
    obj.scale = (1, 1, 1)
    
    # Strip any modifiers
    obj.modifiers.clear()
    return obj

def setup_camera(scale: float, view_label: str, target_z: float = 20.0):
    """Setup calibrated orthographic camera with fixed framing."""
    if view_label not in SUPPORTED_VIEWS:
        sys.stderr.write(f"Unsupported view label: '{view_label}'. Supported: {sorted(list(SUPPORTED_VIEWS))}\n")
        sys.exit(1)

    cam_data = bpy.data.cameras.new(name=f"Camera_{view_label}")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = scale
    cam_data.clip_start = 1.0
    cam_data.clip_end = 2000.0

    cam_obj = bpy.data.objects.new(f"Camera_{view_label}", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    dist = 500.0
    if view_label == "front":
        # Looking along +Y toward origin. Up is +Z, Right is +X.
        cam_obj.location = (0, -dist, target_z)
        cam_obj.rotation_euler = (math.radians(90), 0, 0)
    elif view_label == "top":
        # Looking along -Z toward origin. Up is +Y, Right is +X.
        cam_obj.location = (0, 0, dist)
        cam_obj.rotation_euler = (0, 0, 0)
    elif view_label == "right":
        # Looking along -X toward origin. Up is +Z.
        cam_obj.location = (dist, 0, target_z)
        cam_obj.rotation_euler = (math.radians(90), 0, math.radians(90))

    return cam_obj

def render_silhouette(output_path: str, resolution: int = 512):
    """Render high-contrast binary silhouette mask."""
    scene = bpy.context.scene
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100

    # Ensure stale output is removed before rendering
    if os.path.exists(output_path):
        os.remove(output_path)

    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (1.0, 1.0, 1.0)
    scene.render.film_transparent = True

    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = output_path

    bpy.ops.render.render(write_still=True)
    if not os.path.exists(output_path):
        sys.stderr.write(f"Render output file was not created: {output_path}\n")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stl", required=True, help="Path to STL file")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--view", required=True, help="View label (front, top, right)")
    parser.add_argument("--scale", type=float, default=120.0, help="Camera ortho scale in mm")
    parser.add_argument("--target-z", type=float, default=20.0, help="Focal center Z height")
    parser.add_argument("--resolution", type=int, default=512, help="Image resolution")

    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    args = parser.parse_args(argv)

    os.makedirs(args.output_dir, exist_ok=True)
    setup_scene()
    import_mesh(args.stl)
    setup_camera(args.scale, args.view, target_z=args.target_z)

    out_png = os.path.join(args.output_dir, f"render_{args.view}.png")
    render_silhouette(out_png, resolution=args.resolution)
    print(f"RENDER_SUCCESS: {out_png}")

if __name__ == "__main__":
    main()
