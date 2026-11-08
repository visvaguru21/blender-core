import os
import bpy
import math
import mathutils

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=False)
for obj in bpy.data.objects:
    bpy.data.objects.remove(obj, do_unlink=True)

# Import STL
stl_path = os.path.expanduser('~/Downloads/Knitted_Heart.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
heart = bpy.context.selected_objects[0]
heart.name = 'Heart_Photo_Stand'

# 1. Stand upright (Rotate 90 degrees on X)
heart.rotation_euler[0] = math.radians(90)
bpy.context.view_layer.objects.active = heart
bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

# 2. Re-center and place on Z=0
matrix = heart.matrix_world
verts = [matrix @ v.co for v in heart.data.vertices]
min_x = min([v.x for v in verts])
max_x = max([v.x for v in verts])
min_y = min([v.y for v in verts])
max_y = max([v.y for v in verts])
min_z = min([v.z for v in verts])
max_z = max([v.z for v in verts])

heart.location.x = -(max_x + min_x) / 2
heart.location.y = -(max_y + min_y) / 2
heart.location.z = -min_z
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

# New max_z after centering
total_height = max_z - min_z

# 3. Create Base Cutter (Cut off bottom 2.5mm to make it flat)
cut_height = 2.5
bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(0, 0, cut_height / 2.0)
)
base_cutter = bpy.context.active_object
base_cutter.scale = (100, 100, cut_height)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Apply Boolean Difference for Base
bpy.context.view_layer.objects.active = heart
bool_base = heart.modifiers.new(name='Cut_Base', type='BOOLEAN')
bool_base.operation = 'DIFFERENCE'
bool_base.object = base_cutter
bool_base.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier='Cut_Base')
bpy.data.objects.remove(base_cutter, do_unlink=True)

# Shift down by cut_height so it rests on the floor again
heart.location.z = -cut_height
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
total_height -= cut_height

# 4. Create Slit Cutter (Top cut)
slit_thickness = 1.2
slit_depth = 8.0
bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(0, 0, total_height - (slit_depth / 2.0))
)
slit_cutter = bpy.context.active_object
slit_cutter.scale = (100, slit_thickness, slit_depth + 1.0) # +1.0 so it cleanly clears the top
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Apply Boolean Difference for Slit
bpy.context.view_layer.objects.active = heart
bool_slit = heart.modifiers.new(name='Cut_Slit', type='BOOLEAN')
bool_slit.operation = 'DIFFERENCE'
bool_slit.object = slit_cutter
bool_slit.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier='Cut_Slit')
bpy.data.objects.remove(slit_cutter, do_unlink=True)

# Add Material (Red)
mat = bpy.data.materials.new(name='Heart_Mat')
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get('Principled BSDF')
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.8, 0.05, 0.05, 1.0)
heart.data.materials.append(mat)

# Export and Save
export_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand.stl'))
bpy.ops.wm.stl_export(filepath=export_path, export_selected_objects=False)
blend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand.blend'))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

print('HEART PHOTO STAND COMPLETE')
