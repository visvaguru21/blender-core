import os
import bpy

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=False)
for obj in bpy.data.objects:
    bpy.data.objects.remove(obj, do_unlink=True)

# Import STL
stl_path = os.path.expanduser('~/Downloads/Kunkum Chivil.stl')
bpy.ops.wm.stl_import(filepath=stl_path)
container = bpy.context.selected_objects[0]
container.name = 'Kunkum_Chivil'

# Partition Dimensions (1.5mm)
x_dim = 1.5
# Increased Y dimension significantly to penetrate the container walls and remove any gaps.
# The outer Y dimension is 52.10mm, so 45mm is safely inside the thick walls.
y_dim = 45.0 
z_dim = 25.962

# Center Points
center_x = 25.469
center_y = 26.049
center_z = 1.0 + (z_dim / 2.0) 

# Create partition
bpy.ops.mesh.primitive_cube_add(
    size=1.0, 
    location=(center_x, center_y, center_z)
)
partition = bpy.context.active_object
partition.name = 'Separator_Partition_Gapless'

# Scale to exact dimensions
partition.scale = (x_dim, y_dim, z_dim)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# ONLY REMESH THE PARTITION
bpy.context.view_layer.objects.active = partition
remesh_mod = partition.modifiers.new(name='Voxel_Remesh', type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.2
bpy.ops.object.modifier_apply(modifier='Voxel_Remesh')

# Add Boolean Union Modifier to container
bpy.context.view_layer.objects.active = container
bool_mod = container.modifiers.new(name='Union_Partition', type='BOOLEAN')
bool_mod.operation = 'UNION'
bool_mod.object = partition
bool_mod.solver = 'EXACT'

# Apply Boolean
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

print('PARTITION REMESH AND UNION COMPLETE - GAPLESS')
