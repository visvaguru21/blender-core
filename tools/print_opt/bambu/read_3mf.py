"""Bambu Studio & Slic3r 3MF Project Reader and Parser.

Parses 3MF archives, extracts mesh geometry, identified volumes,
part overrides, height ranges, and project settings.
"""

import os
import zipfile
import json
import xml.etree.ElementTree as ET
from typing import Dict, Any, List, Optional
import numpy as np
import trimesh


class Bambu3MFReader:
    """Parses 3MF files into geometry, metadata, volume structure, and slicer settings."""

    def read_project(self, filepath: str) -> Dict[str, Any]:
        """Parses a .3mf file and returns a structured representation.

        :param filepath: Path to .3mf file
        :return: Dict containing meshes, volumes, config, and metadata
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"3MF file not found: {filepath}")

        with zipfile.ZipFile(filepath, "r") as z:
            file_list = z.namelist()

            # 1. Parse 3D/3dmodel.model
            model_mesh = None
            if "3D/3dmodel.model" in file_list:
                model_xml = z.read("3D/3dmodel.model").decode("utf-8", errors="ignore")
                model_mesh = self._parse_model_xml(model_xml)

            # 2. Parse Metadata/project_settings.config (JSON)
            project_settings = {}
            if "Metadata/project_settings.config" in file_list:
                try:
                    project_settings = json.loads(z.read("Metadata/project_settings.config").decode("utf-8"))
                except Exception:
                    pass

            # 3. Parse Metadata/model_settings.config (XML) or Slic3r_PE_model.config
            volumes_info = []
            if "Metadata/model_settings.config" in file_list:
                cfg_xml = z.read("Metadata/model_settings.config").decode("utf-8", errors="ignore")
                volumes_info = self._parse_model_settings_config(cfg_xml)
            elif "Metadata/Slic3r_PE_model.config" in file_list:
                cfg_xml = z.read("Metadata/Slic3r_PE_model.config").decode("utf-8", errors="ignore")
                volumes_info = self._parse_slic3r_model_config(cfg_xml)

            # 4. Parse layer configuration ranges if present
            layer_ranges = []
            for r_name in ["Metadata/layer_config_ranges.xml", "Metadata/Prusa_Slicer_layer_config_ranges.xml"]:
                if r_name in file_list:
                    r_xml = z.read(r_name).decode("utf-8", errors="ignore")
                    layer_ranges = self._parse_layer_ranges_xml(r_xml)
                    break

            return {
                "filepath": os.path.abspath(filepath),
                "mesh": model_mesh,
                "files_in_archive": file_list,
                "project_settings": project_settings,
                "volumes": volumes_info,
                "layer_ranges": layer_ranges,
            }

    def _parse_model_xml(self, xml_content: str) -> Optional[trimesh.Trimesh]:
        try:
            root = ET.fromstring(xml_content)
            ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
            
            # Find vertices
            vertices = []
            for v_elem in root.findall(".//m:vertex", ns):
                x = float(v_elem.get("x", 0.0))
                y = float(v_elem.get("y", 0.0))
                z = float(v_elem.get("z", 0.0))
                vertices.append([x, y, z])

            if not vertices:
                # Try without namespace if default xmlns not matching
                for v_elem in root.findall(".//vertex"):
                    vertices.append([float(v_elem.get("x", 0)), float(v_elem.get("y", 0)), float(v_elem.get("z", 0))])

            # Find triangles
            triangles = []
            for t_elem in root.findall(".//m:triangle", ns):
                v1 = int(t_elem.get("v1", 0))
                v2 = int(t_elem.get("v2", 0))
                v3 = int(t_elem.get("v3", 0))
                triangles.append([v1, v2, v3])

            if not triangles:
                for t_elem in root.findall(".//triangle"):
                    triangles.append([int(t_elem.get("v1", 0)), int(t_elem.get("v2", 0)), int(t_elem.get("v3", 0))])

            if vertices and triangles:
                return trimesh.Trimesh(vertices=np.array(vertices), faces=np.array(triangles), process=False)
        except Exception:
            pass
        return None

    def _parse_model_settings_config(self, xml_content: str) -> List[Dict[str, Any]]:
        volumes = []
        try:
            root = ET.fromstring(xml_content)
            for part in root.findall(".//part"):
                part_id = part.get("id", "")
                subtype = part.get("subtype", "normal_part")
                params = {}
                name = ""
                for meta in part.findall("metadata"):
                    k = meta.get("key")
                    v = meta.get("value")
                    if k == "name":
                        name = v
                    elif k and v:
                        params[k] = v
                volumes.append({
                    "id": part_id,
                    "name": name,
                    "type": subtype,
                    "params": params
                })
        except Exception:
            pass
        return volumes

    def _parse_slic3r_model_config(self, xml_content: str) -> List[Dict[str, Any]]:
        volumes = []
        try:
            root = ET.fromstring(xml_content)
            for vol in root.findall(".//volume"):
                firstid = vol.get("firstid")
                lastid = vol.get("lastid")
                params = {}
                name = ""
                vol_type = "normal_part"
                for meta in vol.findall("metadata"):
                    k = meta.get("key")
                    v = meta.get("value")
                    if k == "name":
                        name = v
                    elif k == "volume_type":
                        vol_type = v
                    elif k and v:
                        params[k] = v
                volumes.append({
                    "firstid": int(firstid) if firstid is not None else None,
                    "lastid": int(lastid) if lastid is not None else None,
                    "name": name,
                    "type": vol_type,
                    "params": params
                })
        except Exception:
            pass
        return volumes

    def _parse_layer_ranges_xml(self, xml_content: str) -> List[Dict[str, Any]]:
        ranges = []
        try:
            root = ET.fromstring(xml_content)
            for r in root.findall(".//range"):
                min_z = float(r.get("min_z", 0.0))
                max_z = float(r.get("max_z", 0.0))
                opts = {}
                for opt in r.findall("option"):
                    k = opt.get("opt_key")
                    v = opt.get("value")
                    if k and v:
                        opts[k] = v
                ranges.append({
                    "min_z": min_z,
                    "max_z": max_z,
                    "layer_height": opts.get("layer_height"),
                    "params": opts
                })
        except Exception:
            pass
        return ranges
