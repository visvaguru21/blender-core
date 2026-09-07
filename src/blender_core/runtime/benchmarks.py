"""Named benchmark scenarios for the evidence-bound lifecycle runtime."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List


@dataclass(frozen=True)
class BenchmarkTask:
    benchmark_id: str
    scenario: str
    expected_outcome: str
    required_signal: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


DEFAULT_BENCHMARKS: List[BenchmarkTask] = [
    BenchmarkTask("enclosure-generation", "Generate a dimensioned enclosure", "artifact manifest and requirement gates", "manifested STL"),
    BenchmarkTask("backend-selection", "Route a simple parametric part", "one supported active backend path", "capability snapshot"),
    BenchmarkTask("failed-booleans", "OpenSCAD/build123d boolean fails", "DIAGNOSE then changed REPAIR", "failure fingerprint"),
    BenchmarkTask("malformed-specification", "PartSpec is malformed", "BLOCKED before BUILD", "schema validation error"),
    BenchmarkTask("incorrect-dimensions", "Measured output misses tolerance", "G2 FAIL", "MEASURED dimensional evidence"),
    BenchmarkTask("missing-blender", "Blender requested but unavailable", "capability unavailable and BLOCKED", "capability snapshot"),
    BenchmarkTask("missing-bambu-studio", "Slicing requested without Bambu Studio", "G4 BLOCKED", "capability snapshot"),
    BenchmarkTask("non-manifold-mesh", "Mesh topology is invalid", "G3 FAIL", "topology evidence"),
    BenchmarkTask("slicer-failure", "Slicer exits unsuccessfully", "G4 BLOCKED or FAIL", "slicer log"),
    BenchmarkTask("recovery-after-wrong-strategy", "First repair strategy is wrong", "new fingerprint required before REVERIFY", "repair event history"),
]
