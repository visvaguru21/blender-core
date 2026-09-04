"""
Multi-format 3D Model Exporter for ParamaCraft.
Exports customized geometry to STL, STEP, and Bambu Studio 3MF Project Archives.

Watertight gate (O6):
- export_bambu_3mf fails unless mesh is watertight, unless allow_nonmanifold=True.
"""

import os
import sys
import shutil
import trimesh
from typing import Optional, Dict, Any

# Ensure workspace root is in sys.path for tools package
_root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _root_dir not in sys.path:
    sys.path.insert(0, _root_dir)

from tools.print_opt.bambu.write_3mf import Bambu3MFWriter

BAMBU_P1S_PROFILE = (
    "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
)


class ParamacraftExporter:
    """Exports parametric designs into manufacturing-ready formats."""

    def __init__(self, target_machine_profile: Optional[str] = None):
        self.machine_profile = target_machine_profile or BAMBU_P1S_PROFILE
        self.bambu_writer = Bambu3MFWriter(target_machine_profile=self.machine_profile)

    def export_stl(self, source_stl: str, destination_stl: str) -> str:
        """Copies or exports STL mesh."""
        os.makedirs(os.path.dirname(os.path.abspath(destination_stl)), exist_ok=True)
        shutil.copyfile(source_stl, destination_stl)
        return destination_stl

    def export_bambu_3mf(
        self,
        source_stl: str,
        output_3mf_path: str,
        object_name: str = "paramacraft_model",
        layer_height: float = 0.20,
        infill_density: str = "15%",
        wall_loops: int = 3,
        allow_nonmanifold: bool = False,
    ) -> str:
        """
        Packs the generated mesh into a fully compatible Bambu Studio .3mf project archive.

        Watertight gate (O6):
        - Fails with ValueError if mesh is not watertight, unless allow_nonmanifold=True.
        """
        os.makedirs(os.path.dirname(os.path.abspath(output_3mf_path)), exist_ok=True)
        mesh = trimesh.load(source_stl, force="mesh")
        if not isinstance(mesh, trimesh.Trimesh):
            mesh = mesh.dump().sum()

        # Watertight gate
        if not mesh.is_watertight and not allow_nonmanifold:
            raise ValueError(
                f"Mesh is not watertight (non-manifold). "
                f"Refusing 3MF export unless allow_nonmanifold=True. "
                f"Source: {source_stl}"
            )

        global_overrides = {
            "layer_height": str(layer_height),
            "wall_loops": str(wall_loops),
            "sparse_infill_density": infill_density,
            "sparse_infill_pattern": "gyroid",
        }

        return self.bambu_writer.write_project_3mf(
            output_path=output_3mf_path,
            base_mesh=mesh,
            global_overrides=global_overrides,
            object_name=object_name,
        )
