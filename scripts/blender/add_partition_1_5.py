import os
import bpy
import bmesh

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=False)
for obj in bpy.data.objects:
    bpy.data.objects.remove(obj, do_unlink=True)

# Import STL
stl_path = os.path.expanduser('~/Downloads/Kunkum Chivil.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
container = bpy.context.selected_objects[0]
container.name = 'Kunkum_Chivil'

# Partition Dimensions
# Thickness = X axis (1.5mm)
x_dim = 1.5
y_dim = 25.911
z_dim = 25.962

# Center Points from analysis
center_x = 25.469
center_y = 26.049
# Drop it slightly below the inner floor (1.77)
center_z = 1.0 + (z_dim / 2.0) 

# Create partition
bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(center_x, center_y, center_z)
)
partition = bpy.context.active_object
partition.name = 'Separator_Partition_1_5mm'

# Scale to exact dimensions
partition.scale = (x_dim, y_dim, z_dim)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Add Boolean Union Modifier to container
bpy.context.view_layer.objects.active = container
bool_mod = container.modifiers.new(name='Union_Partition', type='BOOLEAN')
bool_mod.operation = 'UNION'
bool_mod.object = partition
bool_mod.solver = 'EXACT'

# Apply modifier
bpy.ops.object.modifier_apply(modifier='Union_Partition')

# Delete original partition object
bpy.data.objects.remove(partition, do_unlink=True)

# Assign a material so user can see it
mat = bpy.data.materials.new(name='Partition_Mat')
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get('Principled BSDF')
if bsdf:
    bsdf.inputs['Base Color'].default_value = (0.2, 0.4, 0.8, 1.0)
if not container.data.materials:
    container.data.materials.append(mat)
else:
    container.data.materials[0] = mat

# Export final STL
export_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Kunkum_Chivil_Partitioned.stl'))
bpy.ops.wm.stl_export(filepath=export_path, export_selected_objects=False)

# Save blend file
blend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Kunkum_Chivil_Partitioned.blend'))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

print('PARTITION ADDITION COMPLETE WITH 1.5MM')
