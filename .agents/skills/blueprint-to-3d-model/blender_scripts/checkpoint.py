import os
import sys

try:
    import bpy
    
    # Save active blend file snapshot before executing mutating python scripts
    filepath = bpy.data.filepath
    if not filepath:
        filepath = os.path.join(os.getcwd(), "artifacts", "checkpoint.blend")
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    bpy.ops.wm.save_as_mainfile(filepath=filepath, copy=True)
    print(f"Checkpoint saved to: {filepath}")
except Exception as e:
    print(f"Checkpoint warning: {e}")
