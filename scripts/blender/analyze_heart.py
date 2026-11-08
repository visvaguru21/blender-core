import os
import bpy

bpy.ops.wm.open_mainfile(filepath=os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'knitted_heart.blend')))
obj = bpy.data.objects.get('Knitted_Heart')

if obj:
    matrix = obj.matrix_world
    verts = [matrix @ v.co for v in obj.data.vertices]
    xs = [v.x for v in verts]
    ys = [v.y for v in verts]
    zs = [v.z for v in verts]
    
    print(f"Heart Dimensions:")
    print(f"X: {min(xs):.2f} to {max(xs):.2f} (Size: {max(xs)-min(xs):.2f})")
    print(f"Y: {min(ys):.2f} to {max(ys):.2f} (Size: {max(ys)-min(ys):.2f})")
    print(f"Z: {min(zs):.2f} to {max(zs):.2f} (Size: {max(zs)-min(zs):.2f})")
    print(f"Location: {obj.location}")
    print(f"Rotation: {obj.rotation_euler}")
