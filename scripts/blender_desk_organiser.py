import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def create_modular_desk_organiser():
    # 1. Clear or prepare collection
    col_name = "Modular_Desk_Organiser_Type_2"
    if col_name in bpy.data.collections:
        col = bpy.data.collections[col_name]
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)

    # Hide all other collections
    for c in bpy.data.collections:
        if c.name != col_name and c.name != "Environment_Lighting":
            c.hide_viewport = True
            c.hide_render = True

    col.hide_viewport = False
    col.hide_render = False
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children.get(col_name)

    # -------------------------------------------------------------------------
    # Dimensions (in meters for Blender, 1m = 1000mm)
    # -------------------------------------------------------------------------
    W = 0.168          # 168 mm total width
    D = 0.116          # 116 mm total depth
    H_back = 0.088     # 88 mm back height
    H_front = 0.036    # 36 mm front height
    R_corner = 0.015   # 15 mm outer corner radius
    T_wall = 0.0035    # 3.5 mm outer wall
    T_floor = 0.004    # 4 mm floor
    T_div = 0.003      # 3 mm divider
    
    W_left = 0.082     # 82 mm phone bay width
    
    # -------------------------------------------------------------------------
    # Material Setup (Authentic Olive Matte PLA)
    # -------------------------------------------------------------------------
    mat_name = "Olive_Matte_PLA"
    if mat_name in bpy.data.materials:
        mat = bpy.data.materials[mat_name]
    else:
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True
    
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Match rich olive-green #68733b
        bsdf.inputs["Base Color"].default_value = (0.16, 0.22, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.05
        elif "Subsurface" in bsdf.inputs:
            bsdf.inputs["Subsurface"].default_value = 0.05

    # -------------------------------------------------------------------------
    # Create Main Organizer Body Mesh
    # -------------------------------------------------------------------------
    # We construct the 3D solid with exact top rim S-curve profile
    bm = bmesh.new()

    # Create outer profile grid / lofts
    # We create a 2D perimeter outline with fluting corrugations
    flute_pitch = 0.0032   # 3.2 mm pitch
    flute_depth = 0.00075  # 0.75 mm depth
    
    # Generate 2D outer perimeter polygon with fluting
    # Rounded rectangle centered at (0, 0)
    # Width W (-W/2 to W/2), Depth D (-D/2 to D/2)
    def get_outer_points():
        pts = []
        # We sample the 4 straight sides + 4 corner arcs
        nx = int((W - 2 * R_corner) / flute_pitch)
        ny = int((D - 2 * R_corner) / flute_pitch)
        
        # Bottom side: Y = -D/2, X from -W/2+R to W/2-R
        for x in np.linspace(-W/2 + R_corner, W/2 - R_corner, nx, endpoint=False):
            pts.append((x, -D/2))
            
        # Bottom-Right corner: (W/2-R, -D/2+R), angles -90 to 0 deg
        for a in np.linspace(-math.pi/2, 0, 7)[1:-1]:
            pts.append((W/2 - R_corner + R_corner*math.cos(a), -D/2 + R_corner + R_corner*math.sin(a)))
            
        # Right side: X = W/2, Y from -D/2+R to D/2-R
        for y in np.linspace(-D/2 + R_corner, D/2 - R_corner, ny, endpoint=False):
            pts.append((W/2, y))
            
        # Top-Right corner: (W/2-R, D/2-R), angles 0 to 90 deg
        for a in np.linspace(0, math.pi/2, 7)[1:-1]:
            pts.append((W/2 - R_corner + R_corner*math.cos(a), D/2 - R_corner + R_corner*math.sin(a)))
            
        # Top side: Y = D/2, X from W/2-R to -W/2+R
        for x in np.linspace(W/2 - R_corner, -W/2 + R_corner, nx, endpoint=False):
            pts.append((x, D/2))
            
        # Top-Left corner: (-W/2+R, D/2-R), angles 90 to 180 deg
        for a in np.linspace(math.pi/2, math.pi, 7)[1:-1]:
            pts.append((-W/2 + R_corner + R_corner*math.cos(a), D/2 - R_corner + R_corner*math.sin(a)))
            
        # Left side: X = -W/2, Y from D/2-R to -D/2+R
        for y in np.linspace(D/2 - R_corner, -D/2 + R_corner, ny, endpoint=False):
            pts.append((-W/2, y))
            
        # Bottom-Left corner: (-W/2+R, -D/2+R), angles 180 to 270 deg
        for a in np.linspace(math.pi, 3*math.pi/2, 7)[1:-1]:
            pts.append((-W/2 + R_corner + R_corner*math.cos(a), -D/2 + R_corner + R_corner*math.sin(a)))
            
        return pts

    import numpy as np
    outer_pts = get_outer_points()

    # Function to calculate height at any Y coordinate along the S-curve
    def get_height(y):
        # Y goes from -D/2 (front) to D/2 (back)
        # Normalized t from 0 (front) to 1 (back)
        t = (y - (-D/2)) / D
        t = max(0.0, min(1.0, t))
        
        # Smooth S-curve transition
        # Front 20% is flat at H_front
        # Back 15% is flat at H_back
        # Middle 65% is smooth cubic hermite / smoothstep
        if t < 0.20:
            return H_front
        elif t > 0.85:
            return H_back
        else:
            u = (t - 0.20) / (0.85 - 0.20)
            # Smoothstep curve: 3u^2 - 2u^3
            s = 3 * u**2 - 2 * u**3
            return H_front + s * (H_back - H_front)

    # Create solid base shell in Blender
    # Let's create the mesh geometry cleanly
    mesh_data = bpy.data.meshes.new("Desk_Organiser_Mesh")
    obj_main = bpy.data.objects.new("Modular_Desk_Organiser", mesh_data)
    col.objects.link(obj_main)
    bpy.context.view_layer.objects.active = obj_main

    # Build bottom loop (Z = 0) and top loop (Z = get_height(y))
    bottom_verts = [bm.verts.new((x, y, 0.0)) for x, y in outer_pts]
    top_verts = [bm.verts.new((x, y, get_height(y))) for x, y in outer_pts]

    # Create side faces
    n = len(outer_pts)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([
            bottom_verts[i],
            bottom_verts[i_next],
            top_verts[i_next],
            top_verts[i]
        ])

    # Bottom face
    bm.faces.new(reversed(bottom_verts))
    # Top face cap
    bm.faces.new(top_verts)

    bm.to_mesh(mesh_data)
    bm.free()
    mesh_data.update()

    obj_main.data.materials.append(mat)
    
    return obj_main

