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
import ast
from typing import Any, Dict, Optional, Tuple
import numpy as np
import trimesh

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


class ParamacraftEngine:
    """Core CAD execution and geometry analysis engine."""

    def __init__(self, openscad_path: Optional[str] = None):
        self.openscad_path = openscad_path or self._detect_openscad()

    def _detect_openscad(self) -> Optional[str]:
        for p in OPENSCAD_PATHS:
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
        # Check system PATH
        try:
            res = subprocess.run(["which", "openscad"], capture_output=True, text=True)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
        return None

    def build_model(
        self,
        template: TemplateMetadata,
        script_path: str,
        parameters: Dict[str, Any],
        output_stl_path: str,
        output_step_path: Optional[str] = None,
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
            if template.engine == TemplateEngine.OPENSCAD:
                self._execute_openscad(script_path, merged_params, output_stl_path)
            elif template.engine == TemplateEngine.BUILD123D:
                self._execute_build123d(
                    script_path, merged_params, output_stl_path, output_step_path
                )
            else:
                raise ValueError(f"Unsupported template engine: {template.engine}")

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

    def _execute_openscad(
        self, script_path: str, params: Dict[str, Any], output_stl_path: str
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

    def _validate_python_script(self, code: str):
        """Validates python scripts to prevent execution of malicious code."""
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            raise RuntimeError(f"Script syntax error: {e}")

        class SecurityValidator(ast.NodeVisitor):
            def visit_Import(self, node):
                for alias in node.names:
                    if alias.name not in ["math", "build123d"]:
                        raise ValueError(f"Importing '{alias.name}' is not allowed for security reasons.")
                self.generic_visit(node)

            def visit_ImportFrom(self, node):
                if node.module not in ["math", "build123d"]:
                    raise ValueError(f"Importing from '{node.module}' is not allowed for security reasons.")
                self.generic_visit(node)

            def visit_Attribute(self, node):
                if node.attr.startswith("__"):
                    raise ValueError(f"Access to dunder attribute '{node.attr}' is not allowed for security reasons.")
                if node.attr in ["sys", "os", "modules"]:
                    raise ValueError(f"Access to restricted attribute '{node.attr}' is not allowed for security reasons.")
                self.generic_visit(node)

            def visit_Name(self, node):
                if node.id.startswith("__"):
                    raise ValueError(f"Access to dunder name '{node.id}' is not allowed for security reasons.")
                if node.id in [
                    "eval", "exec", "open", "globals", "locals", "getattr", "setattr", "delattr",
                    "hasattr", "compile", "type", "dir", "vars", "breakpoint", "memoryview",
                    "importlib", "__import__", "sys", "os", "subprocess", "shutil"
                ]:
                    raise ValueError(f"Access to restricted name '{node.id}' is not allowed for security reasons.")
                self.generic_visit(node)

            def visit_Call(self, node):
                if isinstance(node.func, ast.Name) and node.func.id == "__import__":
                    raise ValueError("Direct call to __import__ is not allowed.")
                self.generic_visit(node)

        validator = SecurityValidator()
        validator.visit(tree)

    def _execute_build123d(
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

        self._validate_python_script(code)

        # Safe builtins
        safe_builtins = {
            "abs": abs, "min": min, "max": max, "float": float, "int": int, "str": str,
            "bool": bool, "round": round, "len": len, "range": range, "sum": sum,
            "any": any, "all": all, "enumerate": enumerate, "zip": zip, "print": print,
            "list": list, "dict": dict, "set": set, "tuple": tuple, "isinstance": isinstance,
            "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
            "__build_class__": __build_class__,
            "__import__": __import__,
        }

        # Build isolated execution scope
        scope = {
            "__builtins__": safe_builtins,
            "params": params,
            "bd": bd,
            "build123d": bd,
            "output_stl_path": output_stl_path,
            "output_step_path": output_step_path,
        }

        # Also inject individual params as globals for convenience
        for k, v in params.items():
            scope[k] = v

        exec(compile(code, script_path, "exec"), scope)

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

    def _inspect_mesh(self, stl_path: str) -> Dict[str, Any]:
        """Loads STL and computes geometric metrics."""
        mesh = trimesh.load(stl_path, force="mesh")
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
        except Exception:
            pass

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
