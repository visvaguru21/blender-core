"""
Data models and schemas for ParamaCraft parametric customizer & editor.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional, Union


class ParameterType(str, Enum):
    NUMBER = "number"
    SLIDER = "slider"
    STRING = "string"
    BOOLEAN = "boolean"
    CHOICE = "choice"
    COLOR = "color"


class TemplateEngine(str, Enum):
    OPENSCAD = "openscad"
    BUILD123D = "build123d"
    BLENDER = "blender"


@dataclass
class ParameterDefinition:
    name: str
    type: ParameterType = ParameterType.SLIDER
    default: Any = 0
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    step: Optional[float] = None
    unit: Optional[str] = None
    description: str = ""
    choices: Optional[List[Union[str, Dict[str, Any]]]] = None
    section: str = "General"

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["type"] = self.type.value
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParameterDefinition":
        data = data.copy()
        if "type" in data and isinstance(data["type"], str):
            data["type"] = ParameterType(data["type"])
        return cls(**data)


@dataclass
class ParameterSection:
    name: str
    description: str = ""
    parameters: List[ParameterDefinition] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": [p.to_dict() for p in self.parameters],
        }


@dataclass
class TemplateMetadata:
    id: str
    name: str
    description: str = ""
    category: str = "General"
    tags: List[str] = field(default_factory=list)
    author: str = "MakerLab / Paramacraft"
    engine: TemplateEngine = TemplateEngine.BUILD123D
    filename: str = ""
    parameters: List[ParameterDefinition] = field(default_factory=list)
    sections: List[str] = field(default_factory=list)
    thumbnail: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "tags": self.tags,
            "author": self.author,
            "engine": self.engine.value,
            "filename": self.filename,
            "parameters": [p.to_dict() for p in self.parameters],
            "sections": self.sections,
            "thumbnail": self.thumbnail,
        }
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemplateMetadata":
        data = data.copy()
        if "engine" in data and isinstance(data["engine"], str):
            data["engine"] = TemplateEngine(data["engine"])
        if "parameters" in data:
            data["parameters"] = [
                ParameterDefinition.from_dict(p) if isinstance(p, dict) else p
                for p in data["parameters"]
            ]
        return cls(**data)


@dataclass
class CustomizationRequest:
    template_id: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    export_format: str = "stl"  # stl, step, 3mf
    task_id: Optional[str] = None


@dataclass
class SlicerMetrics:
    print_time_s: float = 0.0
    print_time_str: str = "0m"
    filament_used_m: float = 0.0
    filament_weight_g: float = 0.0
    layer_count: int = 0
    estimated_cost_usd: float = 0.0
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BuildResult:
    success: bool
    template_id: str
    output_path: Optional[str] = None
    stl_path: Optional[str] = None
    step_path: Optional[str] = None
    three_mf_path: Optional[str] = None
    preview_path: Optional[str] = None
    dimensions_mm: Dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 0.0, "z": 0.0})
    volume_cm3: float = 0.0
    triangle_count: int = 0
    is_watertight: bool = False
    is_manifold: bool = False
    fits_bambu_p1s: bool = True
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    generation_time_ms: float = 0.0
    slicer_metrics: Optional[SlicerMetrics] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if self.slicer_metrics:
            data["slicer_metrics"] = self.slicer_metrics.to_dict()
        return data
