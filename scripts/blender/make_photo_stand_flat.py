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
heart.name = 'Heart_Photo_Stand_Flat'

# 1. Center and place on Z=0 (No rotation!)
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

total_thickness = max_z - min_z  # ~16.59mm

# 2. Create Slit Cutter (Top cut, going down into the flat heart)
slit_thickness = 1.2 # Y axis
slit_width = 100.0   # X axis (cuts completely across)
slit_depth = 8.0     # Z axis (depth into the heart)

# The highest point is at Z = total_thickness
# We want the cutter to go from (total_thickness - slit_depth) up to slightly above the top.
cut_z_center = total_thickness - (slit_depth / 2.0)

# Move the slit slightly back (Y offset) if needed? Usually center Y=0 is good.
# Some hearts have the thickest part slightly higher than the center Y. 
# Let's put it exactly at Y=0.
bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(0, 0, cut_z_center + 1.0) # +1.0 to ensure it clears the top geometry
)
slit_cutter = bpy.context.active_object
slit_cutter.name = 'Slit_Cutter'

# Scale to exact dimensions
# X = width, Y = thickness, Z = depth
slit_cutter.scale = (slit_width, slit_thickness, slit_depth + 2.0)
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
export_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand_Flat.stl'))
bpy.ops.wm.stl_export(filepath=export_path, export_selected_objects=False)
blend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Heart_Photo_Stand_Flat.blend'))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

print('FLAT HEART PHOTO STAND COMPLETE')
