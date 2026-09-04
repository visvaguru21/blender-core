"""Backend-neutral intermediate representation for PartSpec."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

BACKENDS = ("openscad", "build123d", "blender", "fusion")
FEATURE_TYPES = {"hole", "boss", "slot", "rib", "gusset", "thread", "snap_fit", "other"}

def number(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def get_number(data: dict, names: tuple[str, ...], default: float) -> float:
    for name in names:
        if name in data:
            return number(data[name], default)
    return default

def safe_id(value: str) -> str:
    result = "".join(c if c.isalnum() or c in "_-" else "-" for c in (value or "part"))
    result = result.strip("-_") or "part"
    return "part-" + result if result[0].isdigit() else result

@dataclass
class Feature:
    type: str
    name: str
    params: dict[str, Any] = field(default_factory=dict)
    def value(self, name: str, default: float = 0.0) -> float:
        return number(self.params.get(name), default)

@dataclass
class NormalizedPart:
    id: str
    backend: str
    template_id: str | None
    length_mm: float
    width_mm: float
    height_mm: float
    wall_mm: float
    features: list[Feature]
    clearances: dict[str, float]
    printer: dict[str, Any]
    notes: str = ""
    @property
    def module_name(self) -> str:
        return self.id.replace("-", "_")
    @property
    def shape_family(self) -> str:
        hint = f"{self.template_id or ''} {self.notes}".lower()
        if "clip" in hint or "cable" in hint:
            return "cable_clip"
        if any(word in hint for word in ("bin", "tray", "organizer", "box", "enclosure")):
            return "bin"
        return "solid"

def normalize_spec(spec: dict[str, Any]) -> NormalizedPart:
    if not isinstance(spec, dict):
        raise TypeError("spec must be a dictionary")
    dimensions = spec.get("dimensions") if isinstance(spec.get("dimensions"), dict) else {}
    printer = spec.get("printer") if isinstance(spec.get("printer"), dict) else {}
    clearance = spec.get("clearances") if isinstance(spec.get("clearances"), dict) else {}
    nozzle = number(printer.get("nozzle_mm"), 0.4)
    features = []
    for index, raw in enumerate(spec.get("features") or []):
        if not isinstance(raw, dict):
            continue
        feature_type = str(raw.get("type") or "other")
        params = dict(raw.get("params") or {})
        params.update({k: v for k, v in raw.items() if k not in {"type", "name", "params"}})
        features.append(Feature(feature_type if feature_type in FEATURE_TYPES else "other", safe_id(str(raw.get("name") or f"{feature_type}_{index}")), params))
    backend = str(spec.get("backend") or "openscad").lower()
    return NormalizedPart(
        id=safe_id(str(spec.get("id") or "part-001")), backend=backend if backend in BACKENDS else "openscad", template_id=spec.get("template_id"),
        length_mm=get_number(dimensions, ("length_mm", "length", "x"), 80.0), width_mm=get_number(dimensions, ("width_mm", "width", "y"), 40.0), height_mm=get_number(dimensions, ("height_mm", "height", "z"), 20.0),
        wall_mm=get_number(dimensions, ("wall_mm", "wall", "thickness_mm"), max(2.0, nozzle * 3)), features=features,
        clearances={"screw_clearance_mm": number(clearance.get("screw_clearance_mm"), 0.3), "press_fit_mm": number(clearance.get("press_fit_mm"), 0.15), "sliding_fit_mm": number(clearance.get("sliding_fit_mm"), 0.25)},
        printer={"model": printer.get("model", "generic"), "nozzle_mm": nozzle, "bed_mm": printer.get("bed_mm", [220, 220, 250])}, notes=str(spec.get("notes") or ""),
    )
