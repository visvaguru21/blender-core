import os
import sys

try:
    import bpy

    # Set up render settings (Cycles/EEVEE)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if hasattr(bpy.types, 'RenderEngine') else 'CYCLES'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024

    # Ensure output directory exists
    outdir = os.path.join(os.getcwd(), "artifacts", "renders")
    os.makedirs(outdir, exist_ok=True)

    out_path = os.path.join(outdir, "render_matrix.png")
    scene.render.filepath = out_path

    # Perform render
    bpy.ops.render.render(write_still=True)
    print(f"Render matrix output saved to: {out_path}")
except Exception as e:
    print(f"Render matrix error: {e}")
