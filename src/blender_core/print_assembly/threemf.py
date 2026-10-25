"""Bounded 3MF solid import. Surface paint is never guessed into solid regions."""

from pathlib import PurePosixPath
import json
import re
import zipfile
import xml.etree.ElementTree as ET

import numpy as np


CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PRODUCTION = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
UNITS = {"micron": .001, "millimeter": 1, "centimeter": 10, "inch": 25.4, "foot": 304.8, "meter": 1000}


def write_assembly(parts, output_path):
    """Write a generic colored geometry 3MF in assembly coordinates, not a sliced project."""
    import trimesh

    model = ET.Element("model", {"xmlns": CORE, "unit": "millimeter"})
    resources = ET.SubElement(model, "resources")
    materials = ET.SubElement(resources, "basematerials", {"id": "1"})
    colors = list(dict.fromkeys(p["color"].upper() for p in parts))
    for color in colors:
        ET.SubElement(materials, "base", {"name": color, "displaycolor": color})
    build = ET.SubElement(model, "build")
    for index, part in enumerate(parts, 2):
        mesh = trimesh.load_mesh(part["path"], process=False)
        obj = ET.SubElement(resources, "object", {"id": str(index), "name": part["id"], "type": "model", "pid": "1", "pindex": str(colors.index(part["color"].upper()))})
        element = ET.SubElement(obj, "mesh")
        vertices = ET.SubElement(element, "vertices")
        triangles = ET.SubElement(element, "triangles")
        for vertex in mesh.vertices:
            ET.SubElement(vertices, "vertex", dict(zip(("x", "y", "z"), (format(float(v), ".9g") for v in vertex))))
        for triangle in mesh.faces:
            ET.SubElement(triangles, "triangle", dict(zip(("v1", "v2", "v3"), map(str, triangle))))
        ET.SubElement(build, "item", {"objectid": str(index)})
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))
        archive.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="r0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')


def read_solids(path):
    """Return instantiated, transformed, mm solids with constant core colors.

    Core base materials and production component references are supported.
    Painted triangles, texture resources and unknown required extensions fail
    explicitly instead of losing color, units or component transforms.
    """
    import trimesh

    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 4096 or sum(e.file_size for e in entries) > 128 * 1024 * 1024:
            raise ValueError("3MF exceeds the bounded importer size limit")
        names = {e.filename.lower(): e.filename for e in entries}
        if len(names) != len(entries):
            raise ValueError("Ambiguous duplicate 3MF entries")
        documents = {}
        bambu = {}
        filament_colors = []
        if "metadata/model_settings.config" in names:
            raw_settings = archive.read(names["metadata/model_settings.config"])
            if b"<!DOCTYPE" in raw_settings.upper() or b"<!ENTITY" in raw_settings.upper():
                raise ValueError("Invalid Bambu model XML")
            settings = ET.fromstring(raw_settings)
            for obj in settings.findall("object"):
                metadata = {m.get("key"): m.get("value") for m in obj.findall("metadata") if m.get("key")}
                parts = {}
                for part in obj.findall("part"):
                    if part.get("subtype", "normal_part") != "normal_part":
                        raise ValueError("Bambu modifier/negative-volume parts need evaluated solid geometry before decomposition")
                    parts[part.get("id")] = {m.get("key"): m.get("value") for m in part.findall("metadata") if m.get("key")}
                bambu[obj.get("id")] = (metadata, parts)
            if "metadata/project_settings.config" in names:
                filament_colors = json.loads(archive.read(names["metadata/project_settings.config"])).get("filament_colour", [])

        def document(name):
            name = str(PurePosixPath(name.lstrip("/")))
            if ".." in PurePosixPath(name).parts or name.lower() not in names:
                raise ValueError("Missing or invalid 3MF component path")
            name = names[name.lower()]
            if name not in documents:
                raw = archive.read(name)
                if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
                    raise ValueError("3MF XML declarations are unsupported")
                root = ET.fromstring(raw)
                if root.tag != f"{{{CORE}}}model":
                    raise ValueError("Expected a core 3MF model")
                # Resolve namespace prefixes used by requiredextensions.
                from io import BytesIO
                namespaces = dict(item for _, item in ET.iterparse(BytesIO(raw), events=("start-ns",)))
                required = root.get("requiredextensions", "").split()
                if any(namespaces.get(prefix) != PRODUCTION for prefix in required):
                    raise ValueError("Unsupported required 3MF extension")
                if any("paint" in key.lower() for node in root.iter() for key in node.attrib):
                    raise ValueError("Surface-painted 3MF needs volumetric color segmentation; supply closed colored solids or manual planar cuts")
                scale = UNITS.get(root.get("unit", "millimeter"))
                if scale is None:
                    raise ValueError("Unknown 3MF units")
                resources = root.find(f"{{{CORE}}}resources")
                if resources is None:
                    raise ValueError("3MF resources are missing")
                indexed = {obj.get("id"): obj for obj in resources}
                if len(indexed) != len(resources):
                    raise ValueError("Duplicate 3MF resource IDs")
                documents[name] = (root, scale, indexed)
            return name, documents[name]

        def transform(text, scale):
            result = np.eye(4)
            if text:
                values = np.array([float(x) for x in text.split()])
                if len(values) != 12 or not np.isfinite(values).all():
                    raise ValueError("Invalid 3MF transform")
                result[:3, :] = values.reshape(4, 3).T
                result[:3, 3] *= scale
                if abs(np.linalg.det(result[:3, :3])) < 1e-12:
                    raise ValueError("Singular 3MF transform")
            return result

        solids = []

        def visit(name, obj_id, placement, stack=(), root_id=None):
            name, (_, scale, resources) = document(name)
            root_id = obj_id if root_id is None else root_id
            key = (name, obj_id)
            if key in stack or len(stack) > 32 or len(solids) >= 32:
                raise ValueError("Cyclic, deep or excessive 3MF component graph")
            obj = resources.get(obj_id)
            if obj is None or obj.tag != f"{{{CORE}}}object":
                raise ValueError("Missing 3MF object")
            mesh = obj.find(f"{{{CORE}}}mesh")
            components = obj.find(f"{{{CORE}}}components")
            if (mesh is None) == (components is None):
                raise ValueError("3MF object must have either mesh or components")
            if components is not None:
                for child in components:
                    external = child.get(f"{{{PRODUCTION}}}path")
                    if external and not external.startswith("/"):
                        external = str(PurePosixPath(name).parent / external)
                    visit(external or name, child.get("objectid"), placement @ transform(child.get("transform"), scale), stack + (key,), root_id)
                return
            vertices_element = mesh.find(f"{{{CORE}}}vertices")
            triangles_element = mesh.find(f"{{{CORE}}}triangles")
            if vertices_element is None or triangles_element is None or len(triangles_element) > 2_000_000:
                raise ValueError("Missing or excessive 3MF geometry")
            vertices = np.array([[float(v.get(k)) for k in ("x", "y", "z")] for v in vertices_element]) * scale
            faces = []
            properties = set()
            for triangle in triangles_element:
                faces.append([int(triangle.get(k)) for k in ("v1", "v2", "v3")])
                pid = triangle.get("pid", obj.get("pid"))
                p1 = triangle.get("p1", obj.get("pindex", "0"))
                props = [triangle.get(k, p1) for k in ("p1", "p2", "p3")]
                if len(set(props)) != 1:
                    raise ValueError("Interpolated surface color is not a solid region")
                properties.add((pid, props[0]))
            if len(properties) != 1:
                raise ValueError("Multiple surface colors on one mesh need closed color solids or manual cut regions")
            color = None
            pid, index = properties.pop()
            if pid is not None:
                material = resources.get(pid)
                if material is None or material.tag != f"{{{CORE}}}basematerials":
                    raise ValueError("Unsupported 3MF color resource; provide core base materials")
                try:
                    color = list(material)[int(index)].get("displaycolor")
                except (ValueError, IndexError) as exc:
                    raise ValueError("Invalid 3MF color index") from exc
                if not color or not re.fullmatch(r"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?", color):
                    raise ValueError("Invalid 3MF display color")
                color = color[:7]
            metadata, part_metadata = bambu.get(root_id, ({}, {}))
            part_info = part_metadata.get(obj_id, {})
            extruder = part_info.get("extruder", metadata.get("extruder"))
            if color is None and extruder is not None:
                try:
                    index = int(extruder) - 1
                    if index < 0:
                        raise ValueError("Invalid extruder index")
                    color = filament_colors[index]
                except (ValueError, IndexError, TypeError) as exc:
                    raise ValueError("Bambu part color cannot be resolved from filament_colour") from exc
                if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?", color):
                    raise ValueError("Invalid Bambu filament color")
                color = color[:7]
            face_array = np.asarray(faces, dtype=np.int64)
            if vertices.ndim != 2 or vertices.shape[1:] != (3,) or not len(vertices) or face_array.shape[1:] != (3,) or not len(face_array) or face_array.min() < 0 or face_array.max() >= len(vertices):
                raise ValueError("Invalid 3MF triangle indices")
            result = trimesh.Trimesh(vertices=vertices, faces=face_array, process=True)
            if not np.isfinite(result.vertices).all():
                raise ValueError("Nonfinite 3MF vertices")
            result.apply_transform(placement)
            solids.append(dict(mesh=result, color=color, name=part_info.get("name", obj.get("name", obj_id))))

        # Use the OPC model relationship rather than assuming its filename.
        if "_rels/.rels" not in names:
            raise ValueError("3MF root relationships are missing")
        raw_rels = archive.read(names["_rels/.rels"])
        if b"<!DOCTYPE" in raw_rels.upper() or b"<!ENTITY" in raw_rels.upper():
            raise ValueError("Invalid OPC XML")
        rels = ET.fromstring(raw_rels)
        models = [r.get("Target") for r in rels if r.get("Type", "").endswith("/3dmodel") and r.get("TargetMode", "Internal") == "Internal"]
        if len(models) != 1:
            raise ValueError("3MF needs one internal model relationship")
        name, (root, scale, _) = document(models[0])
        build = root.find(f"{{{CORE}}}build")
        if build is None:
            raise ValueError("3MF build is missing")
        for item in build:
            if item.get("printable", "1") == "0":
                continue
            visit(name, item.get("objectid"), transform(item.get("transform"), scale))
        if not solids:
            raise ValueError("3MF contains no printable solids")
        return solids
