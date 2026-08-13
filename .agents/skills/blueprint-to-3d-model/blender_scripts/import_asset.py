import os
import sys

try:
    import bpy

    # Set Blender scene unit scale to millimetres
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 0.001
    bpy.context.scene.unit_settings.length_unit = 'MILLIMETERS'

    # Extract asset path from arguments if provided
    args = sys.argv
    asset_path = None
    for arg in args:
        if arg.endswith((".stl", ".glb", ".gltf", ".obj", ".3mf")):
            asset_path = arg
            break

    if asset_path and os.path.exists(asset_path):
        print(f"Importing asset: {asset_path}")
        if asset_path.endswith(".stl"):
            bpy.ops.wm.stl_import(filepath=asset_path)
        elif asset_path.endswith((".glb", ".gltf")):
            bpy.ops.import_scene.gltf(filepath=asset_path)
        elif asset_path.endswith(".obj"):
            bpy.ops.wm.obj_import(filepath=asset_path)
        elif asset_path.endswith(".3mf"):
            bpy.ops.import_mesh.3mf(filepath=asset_path)

        # Apply all transforms to imported object
        for obj in bpy.context.selected_objects:
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            print(f"Imported object '{obj.name}' with scale 1.0 applied.")
except Exception as e:
    print(f"Asset import error: {e}")
