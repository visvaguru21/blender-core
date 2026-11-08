import os
import bpy

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=False)
for obj in bpy.data.objects:
    bpy.data.objects.remove(obj, do_unlink=True)

# Import STL
stl_path = os.path.expanduser('~/Downloads/Knitted_Heart.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
heart = bpy.context.selected_objects[0]
heart.name = 'Heart_Photo_Stand_Flat_Lobes'

# 1. Center and place on Z=0 (Keep lying down)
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

# After centering, find the new bounds
matrix = heart.matrix_world
verts = [matrix @ v.co for v in heart.data.vertices]
new_max_y = max([v.y for v in verts])
new_max_z = max([v.z for v in verts])
new_min_z = min([v.z for v in verts])

# 2. Create Slit Cutter in the top of the lobes
# The heart is lying down, so the "top" of the lobes is at new_max_y.
# The slit will run along X (width), penetrate into -Y (depth), and have a thickness along Z.
slit_width = 100.0   # X axis (cuts all the way across)
slit_depth = 8.0     # Y axis (depth into the lobes). 
slit_thickness = 1.2 # Z axis (thickness of the photo)

# Center of the cutter:
# Y = new_max_y - (slit_depth / 2) + 1.0 (to ensure it clears the outer geometry)
cut_y = new_max_y - (slit_depth / 2.0) + 1.0
cut_z = (new_max_z + new_min_z) / 2.0  # Dead center of the heart's thickness

bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(0, cut_y, cut_z)
)
slit_cutter = bpy.context.active_object
slit_cutter.name = 'Slit_Cutter_Lobes'

# Scale to dimensions. Y is doubled to account for the +1 offset and ensure deep cut.
slit_cutter.scale = (slit_width, slit_depth + 2.0, slit_thickness)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Apply Boolean Difference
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
export_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand_Flat_Lobes.stl'))
bpy.ops.wm.stl_export(filepath=export_path, export_selected_objects=False)
blend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand_Flat_Lobes.blend'))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

print('FLAT LOBES HEART PHOTO STAND COMPLETE')
