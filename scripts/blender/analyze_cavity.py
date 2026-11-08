import os
import bpy
import numpy as np
import mathutils

bpy.ops.wm.read_factory_settings(use_empty=False)
stl_path = os.path.expanduser('~/Downloads/Kunkum Chivil.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
obj = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]

# Ensure we are working with evaluated geometry in world space
dg = bpy.context.evaluated_depsgraph_get()
obj_eval = obj.evaluated_get(dg)
mesh = obj_eval.to_mesh()
matrix = obj.matrix_world

# 1. Global Bounds
verts = [matrix @ v.co for v in mesh.vertices]
x_coords = [v.x for v in verts]
y_coords = [v.y for v in verts]
z_coords = [v.z for v in verts]

min_x, max_x = min(x_coords), max(x_coords)
min_y, max_y = min(y_coords), max(y_coords)
min_z, max_z = min(z_coords), max(z_coords)

center_x = (max_x + min_x) / 2
center_y = (max_y + min_y) / 2

print(f"Global Bounds:")
print(f"X: {min_x:.3f} to {max_x:.3f} (Center: {center_x:.3f}, Width: {max_x - min_x:.3f})")
print(f"Y: {min_y:.3f} to {max_y:.3f} (Center: {center_y:.3f}, Depth: {max_y - min_y:.3f})")
print(f"Z: {min_z:.3f} to {max_z:.3f} (Height: {max_z - min_z:.3f})")

# 2. Raycast to find inner cavity walls
# We'll shoot rays from the center outward at various Z heights to find the inner walls.
print("\nCavity Analysis (Raycasting from Center):")
z_test_levels = [5.0, 10.0, 15.0, 20.0, 25.0]

import bmesh
bm = bmesh.new()
bm.from_mesh(mesh)
bm.transform(matrix)
bvh = mathutils.bvhtree.BVHTree.FromBMesh(bm)

for z in z_test_levels:
    origin = mathutils.Vector((center_x, center_y, z))
    
    # Shoot +X
    hit_px, _, _, _ = bvh.ray_cast(origin, mathutils.Vector((1, 0, 0)))
    # Shoot -X
    hit_nx, _, _, _ = bvh.ray_cast(origin, mathutils.Vector((-1, 0, 0)))
    
    # Shoot +Y
    hit_py, _, _, _ = bvh.ray_cast(origin, mathutils.Vector((0, 1, 0)))
    # Shoot -Y
    hit_ny, _, _, _ = bvh.ray_cast(origin, mathutils.Vector((0, -1, 0)))
    
    inner_width_x = (hit_px.x - hit_nx.x) if hit_px and hit_nx else 0
    inner_width_y = (hit_py.y - hit_ny.y) if hit_py and hit_ny else 0
    
    print(f"At Z={z:.1f}mm -> Inner X width: {inner_width_x:.3f}mm, Inner Y depth: {inner_width_y:.3f}mm")

obj_eval.to_mesh_clear()
bm.free()
