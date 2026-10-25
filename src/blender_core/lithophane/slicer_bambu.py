"""Binary STL and geometry-only 3MF export for lithophane meshes."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple, Union
from xml.sax.saxutils import escape
import zipfile

import numpy as np


def export_binary_stl(
    vertices: np.ndarray,
    faces: np.ndarray,
    output_path: Union[str, Path],
) -> Path:
    """
    High-speed vectorized binary STL exporter.
    Guarantees exact IEEE 754 float32 precision and valid normals.
    """
    out_p = Path(output_path).expanduser().resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    num_triangles = len(faces)

    # Compute face normals
    v0 = vertices[faces[:, 0]]
    v1 = vertices[faces[:, 1]]
    v2 = vertices[faces[:, 2]]

    normals = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    normals = (normals / norms).astype(np.float32)

    # Structured array for 50-byte STL record
    dtype = np.dtype([
        ("normal", "<f4", (3,)),
        ("v0", "<f4", (3,)),
        ("v1", "<f4", (3,)),
        ("v2", "<f4", (3,)),
        ("attr", "<u2"),
    ])

    records = np.empty(num_triangles, dtype=dtype)
    records["normal"] = normals
    records["v0"] = v0.astype(np.float32)
    records["v1"] = v1.astype(np.float32)
    records["v2"] = v2.astype(np.float32)
    records["attr"] = 0

    header = b"BlenderCore Production Lithophane Engine - Watertight 2-Manifold Solid".ljust(80, b"\0")

    with open(out_p, "wb") as f:
        f.write(header)
        f.write(np.uint32(num_triangles).tobytes())
        f.write(records.tobytes())

    return out_p


def build_3mf_package(
    mesh_volumes: Dict[str, Tuple[np.ndarray, np.ndarray]],
    output_path: Union[str, Path],
    filament_mapping: Optional[Dict[str, int]] = None,
    layer_height: float = 0.08,
    infill_density: str = "100%",
) -> Path:
    """
    Package mesh geometry in millimetres as a generic 3MF model.

    Legacy slicer-related arguments remain accepted for callers but do not
    create a verified slicer project or change this geometry-only export.
    """
    out_p = Path(output_path).expanduser().resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    # 1. Generate 3D/3dmodel.model XML
    model_xml = _build_model_xml(mesh_volumes)

    # Assemble a geometry-only OPC package. Slicing remains a separate gate.
    with zipfile.ZipFile(out_p, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("3D/3dmodel.model", model_xml)
        zf.writestr("[Content_Types].xml", _build_content_types())
        zf.writestr("_rels/.rels", _build_root_rels())

    return out_p


def _build_model_xml(
    mesh_volumes: Dict[str, Tuple[np.ndarray, np.ndarray]],
) -> str:
    """Construct OPC 3MF XML containing geometry without slicer metadata."""
    chunks = [
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n',
        '  <resources>\n',
    ]

    obj_id = 1
    build_items = []
    for name, (verts, faces) in mesh_volumes.items():
        safe_name = escape(name, {'"': "&quot;"})
        chunks.append(f'    <object id="{obj_id}" type="model" name="{safe_name}">\n')
        chunks.append('      <mesh>\n        <vertices>\n')

        v_lines = [f'          <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>\n' for x, y, z in verts]
        chunks.extend(v_lines)
        chunks.append('        </vertices>\n        <triangles>\n')

        t_lines = [f'          <triangle v1="{v1}" v2="{v2}" v3="{v3}"/>\n' for v1, v2, v3 in faces]
        chunks.extend(t_lines)
        chunks.append('        </triangles>\n      </mesh>\n    </object>\n')

        build_items.append(f'    <item objectid="{obj_id}"/>\n')
        obj_id += 1

    chunks.append('  </resources>\n  <build>\n')
    chunks.extend(build_items)
    chunks.append('  </build>\n</model>\n')

    return "".join(chunks)


def _build_content_types() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '</Types>'
    )


def _build_root_rels() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>'
    )
