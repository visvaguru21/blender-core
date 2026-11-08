import bpy
import bmesh
import math
import os

# Clear scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Dimensions (in meters for Blender standard)
# 2.0mm = 0.002 meters wall thickness
wall_thickness = 0.002

inner_width = 0.100  # 10 cm
inner_length = 0.110 # 11 cm
inner_height = 0.030 - wall_thickness # Depth of cut

outer_width = inner_width + (wall_thickness * 2)
outer_length = inner_length + (wall_thickness * 2)
outer_height = 0.030 # 3 cm total height

# 1. Create Outer Box
bpy.ops.mesh.primitive_cube_add(size=1)
outer_box = bpy.context.active_object
outer_box.name = "SimpleProjectorCap"
outer_box.scale = (outer_width, outer_length, outer_height)
# Move it up so base is at Z=0
outer_box.location.z = outer_height / 2
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# 2. Create Inner Box (The Cut)
bpy.ops.mesh.primitive_cube_add(size=1)
inner_box = bpy.context.active_object
inner_box.name = "InnerCut"
# Elongate Z to guarantee it cuts through the bottom completely
inner_box.scale = (inner_width, inner_length, inner_height + 0.01)
# Place it so the solid floor is exactly `wall_thickness` thick at the top
# Wait, if we want a slip-on cap, the floor (solid part) is usually at Z=0 or Z=top.
# Let's make the solid floor at Z=0 to Z=0.0008
inner_box.location.z = wall_thickness + ((inner_height + 0.01) / 2)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# 3. Boolean Difference (Subtract Inner from Outer)
bpy.context.view_layer.objects.active = outer_box
bool_mod = outer_box.modifiers.new(type="BOOLEAN", name="CutInner")
bool_mod.object = inner_box
bool_mod.operation = 'DIFFERENCE'
bool_mod.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier="CutInner")

# Delete inner box
bpy.data.objects.remove(inner_box)

# 4. Export STL
output_path = os.path.expanduser("~/Downloads/Projector_Cap_Simple.stl")

try:
    bpy.ops.export_mesh.stl(filepath=output_path, check_existing=False, use_selection=False, global_scale=1000.0)
except Exception:
    # Fallback for newer blender versions
    bpy.ops.wm.stl_export(filepath=output_path, global_scale=1000.0)

print(f"\\n\\n>>> SUCCESS: Exported STL to {output_path} <<<\\n\\n")
