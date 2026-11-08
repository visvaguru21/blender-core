import os
import bpy
import bmesh
import math

# Clear scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Coordinates for a low-poly cat profile
pts = [
    (0, 0), (0, 5), (-1, 7), (1, 6.5), (3, 7), (4, 4.5), 
    (3.5, 2), (4, 0), (3, 0), (2.5, 1), (1.5, 1), (1.5, 0), 
    (0.5, 0), (-0.5, 1.5), (-2, 0.5), (-3, 3), (-1.5, 1.5)
]

# Create a new mesh and object
mesh = bpy.data.meshes.new("CatProfile")
obj = bpy.data.objects.new("LowPolyCat", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Build the mesh with bmesh
bm = bmesh.new()

# Create vertices
verts = []
for p in pts:
    # Scale points down so the cat is ~7cm tall (0.07m)
    scale_factor = 0.01 
    verts.append(bm.verts.new((p[0] * scale_factor, 0, p[1] * scale_factor)))

# Create face
bm.faces.new(verts)
bm.to_mesh(mesh)
bm.free()

# Extrude the face to make it 3D (Extrude by 1.5cm)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value":(0, 0.015, 0)})
bpy.ops.object.mode_set(mode='OBJECT')

# Export STL
output_path = os.path.expanduser("~/Downloads/Low_Poly_Cat.stl")
try:
    bpy.ops.export_mesh.stl(filepath=output_path, check_existing=False, use_selection=False, global_scale=1000.0)
except Exception:
    # Fallback for newer blender versions
    bpy.ops.wm.stl_export(filepath=output_path, global_scale=1000.0)

print(f"\\n\\n>>> SUCCESS: Exported Low-Poly Cat to {output_path} <<<\\n\\n")
