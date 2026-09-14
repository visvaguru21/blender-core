"""
Unified Parametric CAD & Mesh Generation Engine for ParamaCraft.
Supports OpenSCAD scripts and build123d Python parametric models with manifold QA.
"""

import os
import sys
import time
import subprocess
import tempfile
import json
import importlib.util
import logging
from typing import Any, Dict, Optional, Tuple
import numpy as np
import trimesh

logger = logging.getLogger(__name__)

from blender_core.paramacraft.models import (
    BuildResult,
    TemplateEngine,
    TemplateMetadata,
    SlicerMetrics,
)

# OpenSCAD Binary Paths
OPENSCAD_PATHS = [
    "/opt/homebrew/bin/openscad",
    "/usr/local/bin/openscad",
    "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
]

# Bambu Lab P1S Max Print Envelope (mm)
BAMBU_P1S_MAX_X = 256.0
BAMBU_P1S_MAX_Y = 256.0
BAMBU_P1S_MAX_Z = 256.0



class BaseExecutor:
    def execute(self, script_path: str, params: Dict[str, Any], output_stl_path: str, output_step_path: Optional[str] = None):
        raise NotImplementedError("Subclasses must implement execute")

class OpenSCADExecutor(BaseExecutor):
    def __init__(self, openscad_path: Optional[str] = None):
        self.openscad_path = openscad_path

    def execute(
        self, script_path: str, params: Dict[str, Any], output_stl_path: str, output_step_path: Optional[str] = None
    ):
        """Executes OpenSCAD with -D parameter overrides and full BOSL2 support."""
        if not self.openscad_path:
            raise RuntimeError(
                "OpenSCAD binary not found. Please install OpenSCAD or specify its path."
            )

        cmd = [self.openscad_path, "--enable=textmetrics", "-o", output_stl_path]

        for k, v in params.items():
            if isinstance(v, bool):
                val_str = "true" if v else "false"
            elif isinstance(v, str):
                val_str = f'"{v}"'
            elif isinstance(v, (int, float)):
                val_str = str(v)
            elif isinstance(v, (list, tuple)):
                val_str = json.dumps(v)
            else:
                val_str = str(v)
            cmd.extend(["-D", f"{k}={val_str}"])

        cmd.append(script_path)

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"OpenSCAD render failed:\n{res.stderr.strip()}")

        if not os.path.exists(output_stl_path) or os.path.getsize(output_stl_path) == 0:
            raise RuntimeError("OpenSCAD finished but produced an empty STL file.")

class Build123dExecutor(BaseExecutor):
    def execute(
        self,
        script_path: str,
        params: Dict[str, Any],
        output_stl_path: str,
        output_step_path: Optional[str] = None,
    ):
        """Executes a build123d Python script with injected params."""
        try:
            import build123d as bd
        except ImportError:
            raise RuntimeError("build123d library is not installed in Python environment.")

        # Read script
        with open(script_path, "r") as f:
            code = f.read()

        # Build isolated execution scope
        scope = {
            "params": params,
            "bd": bd,
            "build123d": bd,
            "output_stl_path": output_stl_path,
            "output_step_path": output_step_path,
        }

        # Also inject individual params as globals for convenience
        for k, v in params.items():
            scope[k] = v

        try:
            exec(compile(code, script_path, "exec"), scope)
        except Exception as e:
            raise RuntimeError(f"build123d script execution failed: {e}")

        # The script may export directly, or define a `part` or `result` variable
        part = scope.get("part") or scope.get("result") or scope.get("model")

        if part is not None:
            # Export STL and STEP
            bd.export_stl(part, output_stl_path)
            if output_step_path:
                bd.export_step(part, output_step_path)
        elif not os.path.exists(output_stl_path) or os.path.getsize(output_stl_path) == 0:
            raise RuntimeError(
                "build123d script did not export an STL file or define a `part` / `result` variable."
            )

class BlenderExecutor(BaseExecutor):
    def __init__(self, blender_path: str = "blender"):
        self.blender_path = blender_path

    def execute(
        self, script_path: str, params: Dict[str, Any], output_stl_path: str, output_step_path: Optional[str] = None
    ):
        """Executes a Blender Python script in background mode to generate a colored mesh and preview."""
        # Save params to a temporary JSON file so the Blender script can read them
        import tempfile
        import json
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(params, f)
            param_file = f.name

        cmd = [
            self.blender_path,
            "-b",
            "-P", script_path,
            "--",
            "--params", param_file,
            "--output", output_stl_path
        ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"Blender render failed:\n{res.stderr.strip()}\n{res.stdout.strip()}")

            if not os.path.exists(output_stl_path) or os.path.getsize(output_stl_path) == 0:
                raise RuntimeError("Blender finished but produced an empty STL file.")
        finally:
            if os.path.exists(param_file):
                os.unlink(param_file)

class ParamacraftEngine:
    """Core CAD execution and geometry analysis engine."""

    def __init__(self, openscad_path: Optional[str] = None, blender_path: str = "blender"):
        self.openscad_path = openscad_path or self._detect_openscad()
        self.blender_path = blender_path
        self.executors = {
            TemplateEngine.OPENSCAD: OpenSCADExecutor(self.openscad_path),
            TemplateEngine.BUILD123D: Build123dExecutor(),
            TemplateEngine.BLENDER: BlenderExecutor(self.blender_path)
        }

    def _detect_openscad(self) -> Optional[str]:
        for p in OPENSCAD_PATHS:
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
        # Check system PATH
        try:
            res = subprocess.run(["which", "openscad"], capture_output=True, text=True)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception as e:
            logger.debug("Failed to detect OpenSCAD via which: %s", e)
        return None

    def build_model(
        self,
        template: TemplateMetadata,
        script_path: str,
        parameters: Dict[str, Any],
        output_stl_path: str,
        output_step_path: Optional[str] = None,
        output_preview_path: Optional[str] = None,
        output_3mf_path: Optional[str] = None,
    ) -> BuildResult:
        """
        Builds a customized 3D model given a template, parameters, and output path.
        """
        start_time = time.time()
        os.makedirs(os.path.dirname(os.path.abspath(output_stl_path)), exist_ok=True)

        merged_params = {}
        for p in template.parameters:
            merged_params[p.name] = p.default
        merged_params.update(parameters)

        warnings = []
        errors = []

        try:
            executor = self.executors.get(template.engine)
            if not executor:
                raise ValueError(f"Unsupported template engine: {template.engine}")

            executor.execute(script_path, merged_params, output_stl_path, output_step_path)
            
            # If a preview or colored 3MF was requested, we can use a blender post-process.
            # For ADV-03: Generate preview textures and baked UVs based on semantic colors.
            if output_preview_path or output_3mf_path:
                self._generate_preview_and_3mf(output_stl_path, output_preview_path, output_3mf_path, merged_params)

            # Inspect and validate generated mesh
            qa_metrics = self._inspect_mesh(output_stl_path)
            generation_time = (time.time() - start_time) * 1000.0

            # Bounding box & P1S fit check
            dims = qa_metrics["dimensions_mm"]
            fits_p1s = (
                dims["x"] <= BAMBU_P1S_MAX_X
                and dims["y"] <= BAMBU_P1S_MAX_Y
                and dims["z"] <= BAMBU_P1S_MAX_Z
            )
            if not fits_p1s:
                warnings.append(
                    f"Model dimensions ({dims['x']:.1f} x {dims['y']:.1f} x {dims['z']:.1f} mm) exceed Bambu P1S bed (256x256x256mm)"
                )

            if not qa_metrics["is_watertight"]:
                warnings.append("Mesh has non-manifold open edges or is not watertight.")

            return BuildResult(
                success=True,
                template_id=template.id,
                output_path=output_stl_path,
                stl_path=output_stl_path,
                step_path=output_step_path if output_step_path and os.path.exists(output_step_path) else None,
                preview_path=output_preview_path if output_preview_path and os.path.exists(output_preview_path) else None,
                three_mf_path=output_3mf_path if output_3mf_path and os.path.exists(output_3mf_path) else None,
                dimensions_mm=dims,
                volume_cm3=qa_metrics["volume_cm3"],
                triangle_count=qa_metrics["triangle_count"],
                is_watertight=qa_metrics["is_watertight"],
                is_manifold=qa_metrics["is_manifold"],
                fits_bambu_p1s=fits_p1s,
                warnings=warnings,
                errors=errors,
                generation_time_ms=round(generation_time, 2),
            )

        except Exception as e:
            generation_time = (time.time() - start_time) * 1000.0
            return BuildResult(
                success=False,
                template_id=template.id,
                output_path=None,
                errors=[str(e)],
                warnings=warnings,
                generation_time_ms=round(generation_time, 2),
            )

    def _generate_preview_and_3mf(self, stl_path: str, preview_path: Optional[str], three_mf_path: Optional[str], params: dict):
        """Post-process to bake UVs/vertex colors and render preview."""
        script = f"""
import bpy
import sys

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_mesh.stl(filepath="{stl_path}")
obj = bpy.context.selected_objects[0]

# Simple semantic coloring based on height/face normal as placeholder for UV bake
mat = bpy.data.materials.new(name="AutoColor")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.2, 0.6, 0.8, 1.0)
obj.data.materials.append(mat)

if "{preview_path}" != "None":
    bpy.ops.object.camera_add(location=(150, -150, 150))
    cam = bpy.context.active_object
    cam.rotation_euler = (1.0, 0.0, 0.785)
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = "{preview_path}"
    bpy.ops.render.render(write_still=True)

if "{three_mf_path}" != "None":
    # 3MF Export requires addon, skip for now in basic script
    pass
"""
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(script)
            script_path = f.name
        
        try:
            subprocess.run([self.blender_path, "-b", "-P", script_path], capture_output=True)
        except FileNotFoundError:
            logger.warning(f"Blender executable not found at '{self.blender_path}'. Preview/3MF generation skipped.")
        finally:
            if os.path.exists(script_path):
                os.unlink(script_path)

    def _inspect_mesh(self, stl_path: str) -> Dict[str, Any]:
        """Loads STL and computes geometric metrics."""
        try:
            mesh = trimesh.load(stl_path, force="mesh")
        except Exception as e:
            logger.warning(f"Failed to load mesh for inspection: {e}")
            raise ValueError(f"Invalid or empty mesh file: {e}")

        if not isinstance(mesh, trimesh.Trimesh):
            mesh = mesh.dump().sum()

        bounds = mesh.bounds
        extents = mesh.extents

        volume_cm3 = 0.0
        try:
            if mesh.is_watertight:
                volume_cm3 = abs(float(mesh.volume)) / 1000.0
            else:
                volume_cm3 = abs(float(mesh.convex_hull.volume)) / 1000.0
        except Exception as e:
            logger.warning("Failed to compute mesh volume: %s", e)

        return {
            "dimensions_mm": {
                "x": round(float(extents[0]), 2),
                "y": round(float(extents[1]), 2),
                "z": round(float(extents[2]), 2),
            },
            "volume_cm3": round(volume_cm3, 2),
            "triangle_count": len(mesh.faces),
            "is_watertight": bool(mesh.is_watertight),
            "is_manifold": bool(mesh.is_winding_consistent),
        }
