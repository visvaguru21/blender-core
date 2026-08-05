import bpy

bpy.ops.wm.read_factory_settings(use_empty=False)

if 'Cube' in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects['Cube'], do_unlink=True)

stl_path = '/Users/visva/Downloads/Knitted_Heart.stl'
bpy.ops.wm.stl_import(filepath=stl_path)

# Just optionally rename the imported object
imported_objs = [obj for obj in bpy.context.selected_objects if obj.type == 'MESH']
if imported_objs:
    obj = imported_objs[0]
    obj.name = 'Knitted_Heart'

bpy.ops.wm.save_as_mainfile(filepath='/Users/visva/blender-core/knitted_heart.blend')
print('IMPORTED HEART AND SAVED BLEND FILE')
