import os
import bpy
import numpy as np

bpy.ops.wm.read_factory_settings(use_empty=False)
stl_path = os.path.expanduser('~/Downloads/Kunkum Chivil.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
obj = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]

matrix = obj.matrix_world
obj.data.calc_loop_triangles()

floor_heights = []
for poly in obj.data.polygons:
    normal = matrix.to_3x3() @ poly.normal
    normal.normalize()
    if normal.z > 0.99: # pointing straight up
        # get z of first vertex
        v_idx = poly.vertices[0]
        z = (matrix @ obj.data.vertices[v_idx].co).z
        floor_heights.append(z)

if floor_heights:
    unique_floors, counts = np.unique(np.round(floor_heights, 3), return_counts=True)
    print("\nUpward facing flat surfaces (Floors):")
    for z, count in zip(unique_floors, counts):
        if z < obj.dimensions.z / 2 and count > 10:
            print(f"Floor at Z = {z:.3f} mm (faces: {count})")
