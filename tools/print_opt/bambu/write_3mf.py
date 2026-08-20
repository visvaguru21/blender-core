"""Bambu Studio & Slic3r 3MF Project Assembler and Writer.

Generates watertight 3MF project archives containing parent object meshes,
modifier volumes, per-volume metadata overrides, height ranges, and slicer settings.
"""

import os
import zipfile
import json
import uuid
from typing import List, Dict, Any, Optional
import numpy as np
import trimesh

from tools.print_opt.bambu.keys import validate_volume_parameter, format_volume_value


class Bambu3MFWriter:
    """Assembles and writes 3MF projects containing base meshes and modifier volumes."""

    def __init__(self, target_machine_profile: Optional[str] = None):
        self.target_machine_profile = target_machine_profile

    def write_project_3mf(
        self,
        output_path: str,
        base_mesh: trimesh.Trimesh,
        modifiers: Optional[List[Dict[str, Any]]] = None,
        height_ranges: Optional[List[Dict[str, Any]]] = None,
        global_overrides: Optional[Dict[str, Any]] = None,
        object_name: str = "optimized_part"
    ) -> str:
        """Writes a fully compliant 3MF archive with base geometry and modifier volumes.

        :param output_path: Destination .3mf file path
        :param base_mesh: Main trimesh.Trimesh object
        :param modifiers: List of modifier dicts:
            {
                "id": str,
                "name": str,
                "mesh": trimesh.Trimesh,
                "params": {"wall_loops": 5, "sparse_infill_density": "60%", ...},
                "type": "modifier_part" | "support_enforcer" | "support_blocker" | "negative_part"
            }
        :param height_ranges: List of height range dicts:
            [{"min_z": 0.0, "max_z": 10.0, "layer_height": 0.28, "params": {...}}]
        :param global_overrides: Global project_settings overrides (e.g. {"wall_loops": "3"})
        :param object_name: Base object name
        :return: Absolute path to written 3MF file
        """
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        modifiers = modifiers or []
        height_ranges = height_ranges or []
        global_overrides = global_overrides or {}

        # Validate all modifier parameters first
        for mod in modifiers:
            params = mod.get("params", {})
            for k, v in params.items():
                is_valid, err = validate_volume_parameter(k, v)
                if not is_valid:
                    raise ValueError(f"Invalid modifier parameter for '{mod.get('name', 'unnamed')}': {err}")

        # Construct combined mesh & volume index ranges
        v_base = base_mesh.vertices
        f_base = base_mesh.faces

        all_verts = [v_base]
        all_faces = [f_base]
        v_offset = len(v_base)

        base_body_params = {}
        for k, v in global_overrides.items():
            base_body_params[k] = format_volume_value(k, v)

        volume_descriptors = [
            {
                "id": "1",
                "name": f"{object_name}_body",
                "type": "normal_part",
                "firstid": 0,
                "lastid": len(f_base) - 1,
                "params": base_body_params,
                "face_count": len(f_base),
            }
        ]

        current_face_offset = len(f_base)

        for i, mod in enumerate(modifiers, start=2):
            mod_mesh = mod["mesh"]
            m_v = mod_mesh.vertices
            m_f = mod_mesh.faces + v_offset
            all_verts.append(m_v)
            all_faces.append(m_f)
            v_offset += len(m_v)

            m_firstid = current_face_offset
            m_lastid = current_face_offset + len(mod_mesh.faces) - 1
            current_face_offset += len(mod_mesh.faces)

            formatted_params = {}
            for k, v in mod.get("params", {}).items():
                formatted_params[k] = format_volume_value(k, v)

            volume_descriptors.append({
                "id": str(i),
                "name": mod.get("name", f"modifier_{i-1}"),
                "type": mod.get("type", "modifier_part"),
                "firstid": m_firstid,
                "lastid": m_lastid,
                "params": formatted_params,
                "face_count": len(mod_mesh.faces),
            })

        combined_vertices = np.vstack(all_verts)
        min_x, max_x = v_base[:, 0].min(), v_base[:, 0].max()
        min_y, max_y = v_base[:, 1].min(), v_base[:, 1].max()
        min_z = v_base[:, 2].min()

        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0

        combined_vertices[:, 0] -= center_x
        combined_vertices[:, 1] -= center_y
        combined_vertices[:, 2] -= min_z
        combined_faces = np.vstack(all_faces)

        # 1. Generate 3D/3dmodel.model
        model_xml = self._generate_3dmodel_xml(combined_vertices, combined_faces, object_name)

        # 2. Generate Metadata/model_settings.config
        model_settings_xml = self._generate_model_settings_config(volume_descriptors, object_name)

        # 3. Generate Metadata/Slic3r_PE_model.config for dual compatibility
        slic3r_model_config = self._generate_slic3r_pe_model_config(volume_descriptors, object_name)

        # 4. Generate Metadata/project_settings.config (JSON)
        project_settings_json = self._generate_project_settings_config(global_overrides)

        # 5. Generate Metadata/layer_config_ranges.xml if height ranges exist
        layer_ranges_xml = self._generate_layer_ranges_xml(height_ranges)

        # 6. Read Bambu Studio default profiles and inject global_overrides
        machine_cfg = None
        process_cfg = None
        filament_cfg = None

        m_path = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
        p_path = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/process/0.20mm Standard @BBL X1C.json"
        f_path = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/Bambu PLA Basic @BBL P1S 0.4 nozzle.json"

        if os.path.exists(m_path):
            with open(m_path, "r", encoding="utf-8") as f:
                machine_cfg = f.read()

        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                try:
                    proc_json = json.load(f)
                    proc_json["from"] = "user"
                    proc_json["name"] = f"{object_name}_process"
                    # Apply global overrides directly to active process profile
                    for k, v in global_overrides.items():
                        proc_json[k] = str(v) if not isinstance(v, list) else str(v[0])
                    process_cfg = json.dumps(proc_json, indent=4)
                except Exception:
                    process_cfg = f.read()

        if os.path.exists(f_path):
            with open(f_path, "r", encoding="utf-8") as f:
                try:
                    fil_json = json.load(f)
                    fil_json["filament_density"] = ["1.24"]
                    filament_cfg = json.dumps(fil_json, indent=4)
                except Exception:
                    filament_cfg = f.read()

        # 7. Generate standard [Content_Types].xml and _rels/.rels
        content_types_xml = self._generate_content_types()
        rels_xml = self._generate_rels()

        dummy_png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'

        # 8. Write ZIP archive
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", content_types_xml)
            z.writestr("_rels/.rels", rels_xml)
            z.writestr("3D/3dmodel.model", model_xml)
            z.writestr("Metadata/model_settings.config", model_settings_xml)
            z.writestr("Metadata/Slic3r_PE_model.config", slic3r_model_config)
            z.writestr("Metadata/project_settings.config", project_settings_json)
            if machine_cfg:
                z.writestr("Metadata/machine_settings_1.config", machine_cfg)
            if process_cfg:
                z.writestr("Metadata/process_settings_1.config", process_cfg)
            if filament_cfg:
                z.writestr("Metadata/filament_settings_1.config", filament_cfg)
            z.writestr("Metadata/plate_1.png", dummy_png)
            z.writestr("Metadata/bbl_thumbnail.png", dummy_png)
            if layer_ranges_xml:
                z.writestr("Metadata/layer_config_ranges.xml", layer_ranges_xml)
                z.writestr("Metadata/Prusa_Slicer_layer_config_ranges.xml", layer_ranges_xml)

        return os.path.abspath(output_path)

    def _generate_3dmodel_xml(self, vertices: np.ndarray, faces: np.ndarray, object_name: str) -> str:
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">',
            ' <metadata name="Application">BambuStudio</metadata>',
            ' <resources>',
            '  <object id="1" type="model">',
            '   <mesh>',
            '    <vertices>'
        ]
        for v in vertices:
            lines.append(f'     <vertex x="{v[0]:.6f}" y="{v[1]:.6f}" z="{v[2]:.6f}"/>')
        lines.append('    </vertices>')
        lines.append('    <triangles>')
        for f in faces:
            lines.append(f'     <triangle v1="{f[0]}" v2="{f[1]}" v3="{f[2]}"/>')
        lines.append('    </triangles>')
        lines.append('   </mesh>')
        lines.append('  </object>')
        lines.append(' </resources>')
        lines.append(' <build>')
        lines.append('  <item objectid="1" transform="1 0 0 0 1 0 0 0 1 128 128 0"/>')
        lines.append(' </build>')
        lines.append('</model>\n')
        return '\n'.join(lines)

    def _generate_model_settings_config(self, volumes: List[Dict[str, Any]], object_name: str) -> str:
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<config>',
            '  <object id="1">',
            f'    <metadata key="name" value="{object_name}"/>',
            '    <metadata key="extruder" value="1"/>'
        ]
        for vol in volumes:
            lines.append(f'    <part id="{vol["id"]}" subtype="{vol["type"]}">')
            lines.append(f'      <metadata key="name" value="{vol["name"]}"/>')
            lines.append('      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>')
            lines.append(f'      <metadata key="source_file" value="{object_name}.stl"/>')
            lines.append(f'      <mesh_stat face_count="{vol["face_count"]}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>')
            for k, v in vol.get("params", {}).items():
                lines.append(f'      <metadata key="{k}" value="{v}"/>')
            lines.append('    </part>')

        lines.extend([
            '  </object>',
            '  <plate>',
            '    <metadata key="plater_id" value="1"/>',
            '    <metadata key="plater_name" value=""/>',
            '    <metadata key="locked" value="false"/>',
            '    <metadata key="thumbnail_file" value=""/>',
            '    <metadata key="top_file" value=""/>',
            '    <metadata key="pick_file" value=""/>',
            '    <metadata key="pattern_bbox_file" value=""/>',
            '    <model_instance>',
            '      <metadata key="object_id" value="1"/>',
            '      <metadata key="instance_id" value="0"/>',
            '      <metadata key="identify_id" value="1"/>',
            '    </model_instance>',
            '  </plate>',
            '</config>\n'
        ])
        return '\n'.join(lines)

    def _generate_slic3r_pe_model_config(self, volumes: List[Dict[str, Any]], object_name: str) -> str:
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<config>',
            ' <object id="1" instances_count="1">',
            f'  <metadata type="object" key="name" value="{object_name}"/>'
        ]
        for vol in volumes:
            lines.append(f'  <volume firstid="{vol["firstid"]}" lastid="{vol["lastid"]}">')
            lines.append(f'   <metadata type="volume" key="name" value="{vol["name"]}"/>')
            lines.append(f'   <metadata type="volume" key="volume_type" value="{vol["type"]}"/>')
            lines.append('   <metadata type="volume" key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>')
            for k, v in vol.get("params", {}).items():
                lines.append(f'   <metadata type="volume" key="{k}" value="{v}"/>')
            lines.append('  </volume>')

        lines.extend([
            ' </object>',
            '</config>\n'
        ])
        return '\n'.join(lines)

    def _generate_project_settings_config(self, overrides: Dict[str, Any]) -> str:
        default_config = {
            "version": "01.09.00.00",
            "project_type": "project",
            "origin": "BambuStudio",
            "name": "project_settings",
            "printer_model": ["Bambu Lab P1S"],
            "printer_variant": ["0.4"],
            "printer_settings_id": ["Bambu Lab P1S 0.4 nozzle"],
            "process_settings_id": ["0.20mm Standard @BBL P1S"],
            "filament_settings_id": ["Bambu PLA Basic @BBL P1S 0.4 nozzle"],
            "wall_loops": ["2"],
            "sparse_infill_density": ["15%"],
            "sparse_infill_pattern": ["gyroid"],
            "top_shell_layers": ["3"],
            "bottom_shell_layers": ["3"],
            "initial_layer_print_height": ["0.2"],
            "layer_height": ["0.2"],
            "outer_wall_speed": ["200"],
            "inner_wall_speed": ["300"],
            "sparse_infill_speed": ["300"],
            "travel_speed": ["500"],
            "enable_support": ["0"],
        }
        for k, v in overrides.items():
            default_config[k] = [str(v)] if not isinstance(v, list) else [str(x) for x in v]
        return json.dumps(default_config, indent=4)

    def _generate_slic3r_pe_config(self, overrides: Dict[str, Any]) -> str:
        lines = [
            "; Slic3r PE Project Configuration",
            "layer_height = 0.2",
            "perimeters = 2",
            "fill_density = 15%",
            "fill_pattern = gyroid"
        ]
        for k, v in overrides.items():
            lines.append(f"{k} = {v}")
        return "\n".join(lines) + "\n"

    def _generate_layer_ranges_xml(self, ranges: List[Dict[str, Any]]) -> Optional[str]:
        if not ranges:
            return None
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<objects>',
            ' <object id="1">'
        ]
        for r in ranges:
            min_z = float(r.get("min_z", 0.0))
            max_z = float(r.get("max_z", 10.0))
            lines.append(f'  <range min_z="{min_z:.3f}" max_z="{max_z:.3f}">')
            lh = r.get("layer_height")
            if lh is not None:
                lines.append(f'   <option opt_key="layer_height" value="{lh}"/>')
            for k, v in r.get("params", {}).items():
                lines.append(f'   <option opt_key="{k}" value="{v}"/>')
            lines.append('  </range>')
        lines.append(' </object>')
        lines.append('</objects>\n')
        return '\n'.join(lines)

    def _generate_content_types(self) -> str:
        return '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="config" ContentType="text/xml"/>
 <Default Extension="json" ContentType="application/json"/>
 <Default Extension="png" ContentType="image/png"/>
 <Override PartName="/3D/3dmodel.model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Override PartName="/Metadata/model_settings.config" ContentType="text/xml"/>
 <Override PartName="/Metadata/project_settings.config" ContentType="application/json"/>
 <Override PartName="/Metadata/machine_settings_1.config" ContentType="application/json"/>
 <Override PartName="/Metadata/process_settings_1.config" ContentType="application/json"/>
 <Override PartName="/Metadata/filament_settings_1.config" ContentType="application/json"/>
</Types>
'''

    def _generate_rels(self) -> str:
        return '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/model_settings.config" Id="rel1" Type="http://schemas.bambulab.com/package/2021/model-settings"/>
 <Relationship Target="/Metadata/project_settings.config" Id="rel2" Type="http://schemas.bambulab.com/package/2021/project-settings"/>
</Relationships>
'''
