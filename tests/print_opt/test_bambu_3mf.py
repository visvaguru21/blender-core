"""Unit tests for 3MF project writing, reading, and round-tripping."""

import os
import trimesh

from tools.print_opt.bambu.write_3mf import Bambu3MFWriter
from tools.print_opt.bambu.read_3mf import Bambu3MFReader


def test_3mf_write_and_read_roundtrip(tmp_path):
    out_3mf = str(tmp_path / "test_project.3mf")
    
    base_mesh = trimesh.creation.box(extents=(60, 40, 20))
    mod_mesh = trimesh.creation.cylinder(radius=5.0, height=20.0)
    
    modifiers = [
        {
            "id": "mod_1",
            "name": "mod_fastener",
            "mesh": mod_mesh,
            "params": {"wall_loops": 5, "sparse_infill_density": "60%"},
            "type": "modifier_part"
        }
    ]

    writer = Bambu3MFWriter()
    written_path = writer.write_project_3mf(
        output_path=out_3mf,
        base_mesh=base_mesh,
        modifiers=modifiers,
        global_overrides={"wall_loops": "3"}
    )
    assert os.path.exists(written_path)

    reader = Bambu3MFReader()
    data = reader.read_project(written_path)
    
    assert data["mesh"] is not None
    assert len(data["mesh"].vertices) > 0
    assert len(data["volumes"]) >= 2
    
    mod_vol = next((v for v in data["volumes"] if v.get("name") == "mod_fastener"), None)
    assert mod_vol is not None
    assert mod_vol["type"] == "modifier_part"
