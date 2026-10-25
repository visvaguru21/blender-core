import os
import subprocess
import json
from typing import Dict, Any, List
from PIL import Image
import numpy as np
from blender_core.reconstruction.models.spec import ReconstructionSpec

class RenderError(Exception):
    """Raised when Blender rendering fails or produces invalid output."""
    pass

def analyze_silhouette(png_path: str) -> dict:
    """Analyze rendered PNG silhouette to verify geometry and check asymmetry."""
    img = Image.open(png_path)
    alpha = np.array(img.split()[-1]) # Alpha channel
    mask = alpha > 128
    fg_pixels = int(np.sum(mask))

    if fg_pixels == 0:
        return {
            "path": png_path,
            "dimensions": img.size,
            "fg_pixels": 0,
            "nonempty": False,
            "bbox": None,
            "centroid": None
        }

    y_indices, x_indices = np.where(mask)
    min_x, max_x = int(np.min(x_indices)), int(np.max(x_indices))
    min_y, max_y = int(np.min(y_indices)), int(np.max(y_indices))
    cx = float(np.mean(x_indices))
    cy = float(np.mean(y_indices))

    return {
        "path": png_path,
        "dimensions": img.size,
        "fg_pixels": fg_pixels,
        "nonempty": True,
        "bbox": [min_x, min_y, max_x, max_y],
        "centroid": [round(cx, 1), round(cy, 1)]
    }

def generate_diagnostic_renders(
    stl_path: str,
    output_dir: str,
    spec: ReconstructionSpec,
    views: List[str] = ["front", "top", "right"],
    resolution: int = 512,
    blender_bin: str = "blender"
) -> Dict[str, Any]:
    """
    Run Blender in a separate isolated process to render calibrated diagnostic views.
    Guarantees that stale outputs from prior runs are wiped and never reused.
    """
    if not os.path.exists(stl_path):
        raise FileNotFoundError(f"STL file for rendering not found: {stl_path}")

    # CI and callers can bind rendering to a validated Blender binary without
    # mutating PATH or relying on an unrelated system installation.
    blender_bin = os.environ.get("BLENDER_BIN", blender_bin)

    os.makedirs(output_dir, exist_ok=True)
    bridge_script = os.path.join(os.path.dirname(__file__), "render_bridge.py")

    scale = spec.render_contract.camera_scale
    target_z = spec.geometry.overall_height / 2.0

    render_results = {}

    for view in views:
        out_png = os.path.join(output_dir, f"render_{view}.png")
        out_stats = os.path.join(output_dir, f"render_{view}_stats.json")

        # Stale-output cleanup: remove any preexisting output
        if os.path.exists(out_png):
            os.remove(out_png)
        if os.path.exists(out_stats):
            os.remove(out_stats)

        cmd = [
            blender_bin,
            "-b",
            "-P", bridge_script,
            "--",
            "--stl", stl_path,
            "--output-dir", output_dir,
            "--view", view,
            "--scale", str(scale),
            "--target-z", str(target_z),
            "--resolution", str(resolution)
        ]

        try:
            res = subprocess.run(cmd, check=True, capture_output=True, text=True)
            if "Traceback" in res.stderr or "Error" in res.stderr:
                if not os.path.exists(out_png):
                    raise RenderError(f"Blender script error:\n{res.stderr}")
        except subprocess.CalledProcessError as e:
            raise RenderError(f"Blender failed rendering view '{view}':\nSTDERR:\n{e.stderr}\nSTDOUT:\n{e.stdout}")
        except FileNotFoundError:
            raise RenderError(f"Blender executable '{blender_bin}' not found in PATH.")

        if not os.path.exists(out_png):
            raise RenderError(f"Render output missing for view '{view}'. Blender output:\n{res.stdout}\n{res.stderr}")

        # Analyze using host python's PIL and numpy
        stats = analyze_silhouette(out_png)
        with open(out_stats, "w") as f:
            json.dump(stats, f, indent=2)

        if not stats.get("nonempty", False) or stats.get("fg_pixels", 0) == 0:
            raise RenderError(f"Render for view '{view}' produced an empty foreground mask.")

        render_results[view] = stats

    return render_results
