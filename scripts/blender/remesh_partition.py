import os
import bpy

# Open the existing partitioned file
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Kunkum_Chivil_Partitioned.blend')))

container = bpy.data.objects.get('Kunkum_Chivil')
if container:
    bpy.context.view_layer.objects.active = container
    container.select_set(True)
    
    # Add Remesh Modifier
    remesh_mod = container.modifiers.new(name='Voxel_Remesh', type='REMESH')
    remesh_mod.mode = 'VOXEL'
    
    # The object is ~50x52x30 units (mm). 
    # Voxel size of 0.2mm provides very high resolution for printing while ensuring connected geometry.
    remesh_mod.voxel_size = 0.2 
    remesh_mod.use_smooth_shade = True
    
    # Apply modifier
    bpy.ops.object.modifier_apply(modifier='Voxel_Remesh')
    
    # Export final STL
    export_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Kunkum_Chivil_Partitioned_Remeshed.stl'))
    bpy.ops.wm.stl_export(filepath=export_path, export_selected_objects=True)
    
    # Save blend file
    blend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'Kunkum_Chivil_Partitioned.blend'))
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    
    print('REMESH COMPLETE')
else:
    print('Object not found!')
