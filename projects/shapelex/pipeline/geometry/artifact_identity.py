"""Bind cached geometry and render evidence to the inputs and files they verify."""
from __future__ import annotations

import hashlib
import ast
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENDER_FILES = ("image", "mask", "anchors", "lineart", "depth")

CATEGORY_BUILDERS = {
    'section': ('section_profiles',), 'solid': ('additional_solids',),
    'shape-2d': ('additional_shapes','curved_regions','polygon_regions','organic_regions'),
    'hole': ('additional_holes','additional_slots','helical_threads'),
    'slot': ('additional_slots',), 'protrusion': ('additional_protrusions',),
    'recess': ('additional_recesses',), 'thread-fastener': ('helical_threads','fastener_hardware'),
    'handle': ('handle_profiles',), 'pattern': ('pattern_layouts',),
    'fit-assembly': ('assembly_fits','retention_features'), 'hinge-joint': ('mechanical_joints',),
    'surface': ('surface_patches','additional_surfaces'), 'construction': ('construction_operations',),
    'architecture': ('architecture_profiles','architectural_details'),
    'enclosure': ('enclosure_features',), 'machining': ('machining_features',),
    'furniture': ('furniture_features',), 'joinery': ('joinery_features',),
    'power-transmission': ('power_transmission',), 'sheet-metal': ('sheetmetal_features',),
    'spring-flexure': ('spring_features',), 'edge': ('edge_corner_features',),
    'corner': ('edge_corner_features',), 'deformation': ('deformation_features',),
    'weld': ('weld_features',), 'print-3d': ('print3d_features',),
    'molding-casting': ('molding_casting',), 'texture': ('specialty_features',),
    'jewelry': ('specialty_features',), 'freeform-lattice': ('specialty_features',),
}


def builder_dependencies(category: str) -> dict:
    """Include local transitive imports, including imports inside builder functions."""
    pending=list(CATEGORY_BUILDERS.get(category,()))
    found={}
    while pending:
        name=pending.pop()
        path=HERE/(name+'.py')
        if name in found or not path.is_file():continue
        found[name]=file_sha256(path)
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node,ast.ImportFrom) and node.module:
                pending.append(node.module.split('.')[0])
            elif isinstance(node,ast.Import):
                pending.extend(alias.name.split('.')[0] for alias in node.names)
    return found


def geometry_identity_sha256() -> str:
    # Rendering-only cache changes must not invalidate CAD generation. Include
    # the complete geometry identity logic and its dependency map explicitly.
    names={'file_sha256','builder_dependencies','geometry_source_sha256',
           'geometry_record_is_current','geometry_identity_sha256'}
    tree=ast.parse(Path(__file__).read_text())
    logic=[ast.dump(node,include_attributes=False) for node in tree.body
           if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in names]
    return hashlib.sha256(json.dumps({'logic':logic,'builders':CATEGORY_BUILDERS},sort_keys=True).encode()).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry_source_sha256(entry: dict) -> str:
    # Text edits do not affect the solid. The builder, dimensions, and kernel do.
    packages = {}
    for package in ("build123d", "cadquery-ocp", "cadquery-ocp-novtk", "trimesh"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            packages[package] = "unavailable"
    import OCP
    packages["OCP-module"] = getattr(OCP,"__version__","unavailable")
    source = {
        "entry": {key: entry.get(key) for key in ("id", "code", "category", "variant", "family", "sampleDims")},
        "generator": file_sha256(HERE / "generate.py"),
        "assemblyContract": file_sha256(HERE / "assembly_contract.py"),
        "sectionBuilder": file_sha256(HERE / "section_profiles.py") if entry.get("category") == "section" else None,
        "solidBuilder": file_sha256(HERE / "additional_solids.py") if entry.get("category") == "solid" else None,
        "slotBuilder": file_sha256(HERE / "additional_slots.py") if entry.get("category") == "slot" else None,
        "protrusionBuilder": file_sha256(HERE / "additional_protrusions.py") if entry.get("category") == "protrusion" else None,
        "holeBuilder": {name: file_sha256(HERE / name) for name in ("additional_holes.py", "additional_slots.py")} if entry.get("category") == "hole" else None,
        "recessBuilder": file_sha256(HERE / "additional_recesses.py") if entry.get("category") == "recess" else None,
        "shapeBuilder": {name:file_sha256(HERE / name) for name in ("additional_shapes.py","curved_regions.py","polygon_regions.py")} if entry.get("category") == "shape-2d" else None,
        "threadBuilder": {name: file_sha256(HERE / name) for name in ("helical_threads.py", "fastener_hardware.py")} if entry.get("category") in {"hole", "thread-fastener"} else None,
        "handleBuilder": {name: file_sha256(HERE / name) for name in ("handle_profiles.py", "fastener_hardware.py", "helical_threads.py")} if entry.get("category") == "handle" else None,
        "patternBuilder": {name: file_sha256(HERE / name) for name in ("pattern_layouts.py", "fastener_hardware.py")} if entry.get("category") == "pattern" else None,
        "fitBuilder": {name: file_sha256(HERE / name) for name in ("assembly_fits.py", "retention_features.py", "fastener_hardware.py", "helical_threads.py")} if entry.get("category") == "fit-assembly" else None,
        "jointBuilder": {name: file_sha256(HERE / name) for name in ("mechanical_joints.py", "fastener_hardware.py")} if entry.get("category") == "hinge-joint" else None,
        "surfaceBuilder": {name: file_sha256(HERE / name) for name in ("surface_patches.py", "additional_surfaces.py")} if entry.get("category") == "surface" else None,
        "constructionOperationBuilder": file_sha256(HERE / "construction_operations.py") if entry.get("category") == "construction" else None,
        "architectureProfileBuilder": file_sha256(HERE / "architecture_profiles.py") if entry.get("category") == "architecture" else None,
        "identity": geometry_identity_sha256(),
        "builderDependencies": builder_dependencies(entry.get('category','')),
        "packages": packages,
    }
    return hashlib.sha256(json.dumps(source, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def renderer_source_sha256(renderer: str) -> str:
    script = "render_blender.py" if renderer == "blender" else "render_cpu.py"
    hashes = {name: file_sha256(HERE / name) for name in (script, "render_cpu.py", "render_passes.py", "material_roles.py", "section_views.py", "flat_outline.py", "model_anchors.py", "artifact_identity.py")}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def write_bytes_if_changed(path: Path, contents: bytes) -> bool:
    if path.is_file() and path.read_bytes() == contents:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(contents)
    temporary.replace(path)
    return True


def write_json_if_changed(path: Path, value: dict) -> bool:
    return write_bytes_if_changed(path, (json.dumps(value, indent=2) + "\n").encode())


def geometry_record_is_current(entry: dict, record: dict, root: Path) -> bool:
    try:
        cleanup = record.get('exportCleanup', {})
        surface = record.get("geometryKind") == "open-surface"
        topology_matches = (record.get("stlWatertight") is False
                            and isinstance(record.get("brepSurfaceAreaMm2"), (int, float))
                            and record["brepSurfaceAreaMm2"] > 0
                            and isinstance(record.get("stlSurfaceAreaMm2"), (int, float))
                            and record["stlSurfaceAreaMm2"] > 0) if surface else record.get("stlWatertight") is True
        return (
            record.get("sourceSha256") == geometry_source_sha256(entry)
            and record.get("brepValid") is True and topology_matches
            and file_sha256(root / "final.stl") == record.get("stlSha256")
            and cleanup.get('rawArtifact') in {'final.stl', 'raw-export.stl'}
            and file_sha256(root / cleanup['rawArtifact']) == cleanup.get('rawStlSha256')
            and json.loads((root / "geometry.json").read_text()) == record
        )
    except (OSError, ValueError, TypeError):
        return False


def verify_mesh_identity(record: dict, root: Path) -> str:
    actual = file_sha256(root / "final.stl")
    if actual != record.get("stlSha256"):
        raise ValueError(f"{record['id']}: STL hash differs from its measured geometry record; rebuild geometry first")
    return actual


def stamp_render_record(render: dict, geometry: dict, root: Path, renderer: str) -> dict:
    render.update({
        "sourceStlSha256": verify_mesh_identity(geometry, root),
        "sourceGeometryInputsSha256": render_inputs_sha256(geometry),
        "rendererKind": renderer,
        "rendererSourceSha256": renderer_source_sha256(renderer),
        "artifactSha256": {key: file_sha256(root / render[key]) for key in RENDER_FILES if render.get(key)},
    })
    return render


def render_inputs_sha256(geometry: dict) -> str:
    inputs={key:geometry.get(key) for key in ('id','category','parameters','geometryKind','brepBoundsMm')}
    return hashlib.sha256(json.dumps(inputs,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def render_record_is_current(render: dict, geometry: dict, root: Path) -> bool:
    try:
        mesh_hash = verify_mesh_identity(geometry, root)
        renderer = render.get("rendererKind")
        if renderer not in {"cpu", "blender"} or render.get("sourceStlSha256") != mesh_hash:
            return False
        if render.get('sourceGeometryInputsSha256')!=render_inputs_sha256(geometry):
            return False
        if render.get("rendererSourceSha256") != renderer_source_sha256(renderer):
            return False
        hashes = render.get("artifactSha256", {})
        for key in RENDER_FILES:
            path = root / render[key]
            if not path.resolve().is_relative_to(root.resolve()) or file_sha256(path) != hashes.get(key):
                return False
        anchors = json.loads((root / render["anchors"]).read_text())
        return anchors.get("sourceStlSha256") == mesh_hash
    except (OSError, ValueError, TypeError, KeyError):
        return False


def require_current_geometry(root: Path, records: list[dict]) -> None:
    """Reject obsolete source evidence before spending time rendering it."""
    import yaml
    entries = {entry["id"]: entry for entry in yaml.safe_load((root / "content/entries.yaml").read_text())}
    geometry_root = root / "pipeline/output/geometry"
    stale = [record["id"] for record in records
             if record["id"] not in entries or not geometry_record_is_current(
                 entries[record["id"]], record, geometry_root / record["id"])]
    if stale:
        sample = ", ".join(stale[:8])
        raise ValueError(f"Geometry source or artifacts are stale for {len(stale)} entries ({sample}); rebuild geometry before rendering")
