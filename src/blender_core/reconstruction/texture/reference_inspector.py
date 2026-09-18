"""
Phase T1 - Reference asset inspection.

Inspect the *reference* material/scene and produce a fully classified inventory
of everything a transfer would depend on: material assignments, image
dependencies (and their availability + channel interpretation), UV layers,
shader-node connections, coordinate sources / mapping transforms,
bump/normal/displacement paths, geometry modifiers and repeated mesh features,
and multiple pattern-bearing regions.

Exit gate: *every* transferred dependency is available and classified, or the
transfer is blocked with an explanation (:class:`UnresolvedDependencyError`).

The inspector operates on a plain, serialisable *scene description* (dicts),
which is exactly what a Blender ``bpy`` adapter would export. Keeping the input
abstract means this logic is fully testable without a live Blender.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Supported shader-node subset (Phase T1 / T3). Anything outside this set is a
# reported, unresolved dependency rather than a silently dropped one.
# ---------------------------------------------------------------------------
SUPPORTED_SHADER_NODES = {
    "TexImage",
    "TexChecker",
    "TexNoise",
    "TexGradient",
    "TexCoord",
    "Mapping",
    "BsdfPrincipled",
    "NormalMap",
    "Bump",
    "Displacement",
    "MixRGB",
    "ColorRamp",
    "Math",
    "SeparateXYZ",
    "CombineXYZ",
    "RGB",
    "Value",
    "OutputMaterial",
}

# Channel interpretations we distinguish so colour data is never mixed with
# scalar/vector data during transfer.
COLOR_DATA = "color"          # sRGB colour (base color, etc.)
NON_COLOR_SCALAR = "scalar"   # roughness/metallic/height (non-color, 1ch)
NON_COLOR_VECTOR = "vector"   # normal maps / tangent vectors (non-color, 3ch)
CHANNEL_INTERPRETATIONS = (COLOR_DATA, NON_COLOR_SCALAR, NON_COLOR_VECTOR)


class UnresolvedDependencyError(Exception):
    """Raised when a reference dependency cannot be resolved / classified."""


@dataclass
class ImageDependency:
    name: str
    path: str
    available: bool
    channel_interpretation: str  # one of CHANNEL_INTERPRETATIONS
    colorspace: str = ""
    role: str = ""               # base_color | roughness | normal | height | ...


@dataclass
class ShaderNode:
    name: str
    node_type: str
    supported: bool
    inputs: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CoordinateSource:
    node_name: str
    source: str                  # "uv" | "generated" | "object" | "world"
    mapping_transform: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReliefPath:
    kind: str                    # "bump" | "normal" | "displacement"
    image: Optional[str] = None
    strength: float = 1.0
    affects_geometry: bool = False


@dataclass
class RepeatedFeature:
    """A repeated mesh detail distinguished from the carrier surface."""
    name: str
    motif_family: str            # rib | dot | groove | unknown
    count: int
    is_carrier: bool = False


@dataclass
class ReferenceInspection:
    representation: str          # image | procedural | relief | hybrid
    material_assignments: List[str] = field(default_factory=list)
    images: List[ImageDependency] = field(default_factory=list)
    uv_layers: List[str] = field(default_factory=list)
    shader_nodes: List[ShaderNode] = field(default_factory=list)
    coordinate_sources: List[CoordinateSource] = field(default_factory=list)
    relief_paths: List[ReliefPath] = field(default_factory=list)
    geometry_modifiers: List[str] = field(default_factory=list)
    repeated_features: List[RepeatedFeature] = field(default_factory=list)
    pattern_regions: List[str] = field(default_factory=list)
    unresolved_dependencies: List[str] = field(default_factory=list)

    # -- gates --------------------------------------------------------------
    def is_transferable(self) -> bool:
        return not self.unresolved_dependencies

    def assert_transferable(self) -> None:
        if self.unresolved_dependencies:
            raise UnresolvedDependencyError(
                "Reference has unresolved dependencies; transfer blocked:\n  - "
                + "\n  - ".join(self.unresolved_dependencies)
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "representation": self.representation,
            "material_assignments": self.material_assignments,
            "images": [i.__dict__ for i in self.images],
            "uv_layers": self.uv_layers,
            "shader_nodes": [n.__dict__ for n in self.shader_nodes],
            "coordinate_sources": [c.__dict__ for c in self.coordinate_sources],
            "relief_paths": [r.__dict__ for r in self.relief_paths],
            "geometry_modifiers": self.geometry_modifiers,
            "repeated_features": [f.__dict__ for f in self.repeated_features],
            "pattern_regions": self.pattern_regions,
            "unresolved_dependencies": self.unresolved_dependencies,
        }


def _classify_channel(role: str, declared: Optional[str]) -> str:
    """Preserve color vs scalar/vector distinction. Declared value wins."""
    if declared in CHANNEL_INTERPRETATIONS:
        return declared
    role = (role or "").lower()
    if role in ("normal", "tangent", "bump_vector"):
        return NON_COLOR_VECTOR
    if role in ("roughness", "metallic", "height", "displacement", "specular", "ao"):
        return NON_COLOR_SCALAR
    return COLOR_DATA


def _image_available(entry: Dict[str, Any]) -> bool:
    """An image is available if explicitly flagged, or its path exists on disk."""
    if "available" in entry:
        return bool(entry["available"])
    path = entry.get("path", "")
    return bool(path) and os.path.exists(path)


def inspect_reference(reference: Dict[str, Any]) -> ReferenceInspection:
    """Inspect an abstract reference scene/material description.

    ``reference`` is a dict with optional keys:
        ``material_assignments``, ``images``, ``uv_layers``, ``shader_nodes``,
        ``coordinate_sources``, ``relief_paths``, ``geometry_modifiers``,
        ``repeated_features``, ``pattern_regions``, ``representation``.

    Unresolved dependencies (missing images, unsupported nodes, missing UV for
    UV-based coordinate sources, ambiguous repeated geometry) are recorded.
    """
    unresolved: List[str] = []

    # --- images: availability + channel interpretation --------------------
    images: List[ImageDependency] = []
    for entry in reference.get("images", []):
        role = entry.get("role", "")
        avail = _image_available(entry)
        images.append(
            ImageDependency(
                name=entry.get("name", entry.get("path", "unnamed")),
                path=entry.get("path", ""),
                available=avail,
                channel_interpretation=_classify_channel(
                    role, entry.get("channel_interpretation")
                ),
                colorspace=entry.get("colorspace", ""),
                role=role,
            )
        )
        if not avail:
            unresolved.append(
                f"image '{images[-1].name}' ({entry.get('path','?')}) is missing"
            )

    # --- shader nodes: supported-subset check -----------------------------
    shader_nodes: List[ShaderNode] = []
    for entry in reference.get("shader_nodes", []):
        ntype = entry.get("type", entry.get("node_type", "Unknown"))
        supported = ntype in SUPPORTED_SHADER_NODES
        shader_nodes.append(
            ShaderNode(
                name=entry.get("name", ntype),
                node_type=ntype,
                supported=supported,
                inputs=entry.get("inputs", {}),
            )
        )
        if not supported:
            unresolved.append(
                f"shader node '{shader_nodes[-1].name}' has unsupported type '{ntype}'"
            )

    uv_layers = list(reference.get("uv_layers", []))

    # --- coordinate sources / mapping transforms --------------------------
    coordinate_sources: List[CoordinateSource] = []
    for entry in reference.get("coordinate_sources", []):
        src = entry.get("source", "uv")
        coordinate_sources.append(
            CoordinateSource(
                node_name=entry.get("node_name", "TexCoord"),
                source=src,
                mapping_transform=entry.get("mapping_transform", {}),
            )
        )
        if src == "uv" and not uv_layers:
            unresolved.append(
                f"coordinate source '{coordinate_sources[-1].node_name}' needs a UV "
                "layer but the reference has none"
            )

    # --- bump / normal / displacement paths -------------------------------
    relief_paths: List[ReliefPath] = []
    for entry in reference.get("relief_paths", []):
        rp = ReliefPath(
            kind=entry.get("kind", "bump"),
            image=entry.get("image"),
            strength=float(entry.get("strength", 1.0)),
            affects_geometry=bool(entry.get("affects_geometry", False)),
        )
        relief_paths.append(rp)
        # A relief path that references an image must have that image available.
        if rp.image is not None:
            known = {i.name for i in images if i.available}
            if rp.image not in known:
                unresolved.append(
                    f"relief path '{rp.kind}' references unavailable image '{rp.image}'"
                )

    # --- repeated geometry vs carrier -------------------------------------
    repeated_features: List[RepeatedFeature] = []
    for entry in reference.get("repeated_features", []):
        fam = entry.get("motif_family", "unknown")
        rf = RepeatedFeature(
            name=entry.get("name", "feature"),
            motif_family=fam,
            count=int(entry.get("count", 0)),
            is_carrier=bool(entry.get("is_carrier", False)),
        )
        repeated_features.append(rf)
        if not rf.is_carrier and fam == "unknown":
            unresolved.append(
                f"repeated feature '{rf.name}' has an ambiguous motif family; "
                "manual confirmation required"
            )

    # --- representation inference / carry-through -------------------------
    representation = reference.get("representation")
    if not representation:
        representation = _infer_representation(images, shader_nodes, relief_paths,
                                               repeated_features)

    return ReferenceInspection(
        representation=representation,
        material_assignments=list(reference.get("material_assignments", [])),
        images=images,
        uv_layers=uv_layers,
        shader_nodes=shader_nodes,
        coordinate_sources=coordinate_sources,
        relief_paths=relief_paths,
        geometry_modifiers=list(reference.get("geometry_modifiers", [])),
        repeated_features=repeated_features,
        pattern_regions=list(reference.get("pattern_regions", [])),
        unresolved_dependencies=unresolved,
    )


def _infer_representation(images, shader_nodes, relief_paths, repeated_features) -> str:
    has_geo = any(not f.is_carrier for f in repeated_features)
    has_geo_relief = any(r.affects_geometry for r in relief_paths) or has_geo
    procedural_nodes = {"TexNoise", "TexChecker", "TexGradient"}
    has_procedural = any(n.node_type in procedural_nodes for n in shader_nodes)
    has_image = bool(images)

    kinds = sum([has_image, has_procedural, has_geo_relief])
    if kinds > 1:
        return "hybrid"
    if has_geo_relief:
        return "relief"
    if has_procedural:
        return "procedural"
    return "image"
