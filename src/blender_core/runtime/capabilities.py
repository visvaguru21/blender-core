"""Skill capability registry and conservative task routing."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, Iterable, List, Optional

from .contracts import Capability, CapabilityStatus


# Existing SKILL.md frontmatter supplies the identity and trigger wording.  The
# following operational facts are deliberately kept here, where they can be
# audited and adjusted without changing the prose workflows.
_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "cad-spec-driven-design": {
        "lifecycle_roles": ["DEFINE", "PLAN"], "intents": ["design", "specification"],
        "geometry_types": ["parametric", "mechanical"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["requirements"], "output_artifacts": ["part-spec"],
        "risk_level": "medium", "estimated_cost": "low", "expected_latency": "low", "failure_categories": ["SPECIFICATION", "DIMENSION"], "recovery_strategies": ["clarify-datum", "validate-relations"],
    },
    "blueprint-to-3d-model": {
        "lifecycle_roles": ["DISCOVER", "PLAN", "VERIFY"], "intents": ["blueprint", "photo", "reconstruction"],
        "geometry_types": ["drawing", "mesh", "parametric"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["reference-image", "drawing"], "output_artifacts": ["build-spec", "evidence"],
        "risk_level": "high", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["SPECIFICATION", "DIMENSION", "REASONING"], "recovery_strategies": ["request-scale", "measure-reference"],
    },
    "blender-verified-workflow": {
        "lifecycle_roles": ["BUILD", "VERIFY"], "intents": ["blender", "scene", "mesh"],
        "geometry_types": ["mesh", "organic"], "manufacturing_methods": ["render", "fdm"],
        "required_tools": ["blender"], "required_services": ["blender_bridge"], "input_artifacts": ["blend", "stl", "obj"], "output_artifacts": ["stl", "evidence-view"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["BLENDER", "MESH", "DIMENSION"], "recovery_strategies": ["checkpoint", "round-trip-export"],
    },
    "parametric-tdd-and-qa": {
        "lifecycle_roles": ["VERIFY", "REVERIFY", "REVIEW"], "intents": ["qa", "verification", "regression"],
        "geometry_types": ["parametric", "mesh"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["stl", "spec"], "output_artifacts": ["gate-result", "qa-report"],
        "risk_level": "medium", "estimated_cost": "low", "expected_latency": "low", "failure_categories": ["MESH", "DIMENSION"], "recovery_strategies": ["negative-fixture", "feature-measurement"],
    },
    "adaptive-print-optimization": {
        "lifecycle_roles": ["PLAN", "MEASURE", "VERIFY"], "intents": ["optimize", "reinforcement", "orientation"],
        "geometry_types": ["stl", "3mf"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["stl", "slice-report"], "output_artifacts": ["3mf", "comparison-report"],
        "risk_level": "high", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["SLICER", "MESH"], "recovery_strategies": ["controlled-baseline", "limit-iterations"], "status": "experimental",
    },
    "print-performance-audit": {
        "lifecycle_roles": ["MEASURE", "VERIFY", "REVIEW"], "intents": ["slice", "print", "budget"],
        "geometry_types": ["stl", "3mf"], "manufacturing_methods": ["fdm"],
        "required_tools": ["bambu_studio"], "required_services": [], "input_artifacts": ["stl", "3mf"], "output_artifacts": ["slice-report", "gate-result"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["SLICER", "ENVIRONMENT"], "recovery_strategies": ["verify-job-identity", "inspect-profile"],
    },
    "advisor-orchestrator-cad": {
        "lifecycle_roles": ["PLAN", "REVIEW"], "intents": ["assembly", "orchestration"],
        "geometry_types": ["assembly"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["interface-contract"], "output_artifacts": ["integration-plan"],
        "risk_level": "high", "estimated_cost": "high", "expected_latency": "high", "failure_categories": ["REASONING", "DIMENSION"], "recovery_strategies": ["separate-interfaces", "escalate-conflict"], "status": "reference-only",
    },
    "paramacraft-template-authoring": {
        "lifecycle_roles": ["BUILD", "VERIFY"], "intents": ["template", "openscad", "build123d"],
        "geometry_types": ["parametric"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["part-spec"], "output_artifacts": ["template", "stl"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["CAD_BACKEND", "SECURITY"], "recovery_strategies": ["validate-parameters", "compile-template"],
    },
    "blender-geometry-nodes": {
        "lifecycle_roles": ["BUILD", "VERIFY"], "intents": ["geometry-nodes", "procedural"],
        "geometry_types": ["mesh", "procedural"], "manufacturing_methods": ["render", "fdm"],
        "required_tools": ["blender"], "required_services": ["blender_bridge"], "input_artifacts": ["blend"], "output_artifacts": ["blend", "stl"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["BLENDER", "MESH"], "recovery_strategies": ["evaluate-instances", "bound-complexity"],
    },
    "blender-product-rendering": {
        "lifecycle_roles": ["BUILD", "REVIEW"], "intents": ["render", "product-image", "turntable"],
        "geometry_types": ["mesh", "scene"], "manufacturing_methods": ["render"],
        "required_tools": ["blender"], "required_services": ["blender_bridge"], "input_artifacts": ["blend", "mesh"], "output_artifacts": ["png", "turntable"],
        "risk_level": "low", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["BLENDER"], "recovery_strategies": ["preview-render", "preserve-geometry"],
    },
    "mesh-repair-and-retopology": {
        "lifecycle_roles": ["DIAGNOSE", "REPAIR", "REVERIFY"], "intents": ["repair", "retopology", "scan"],
        "geometry_types": ["mesh", "scan"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["stl", "obj"], "output_artifacts": ["repaired-mesh", "comparison-report"],
        "risk_level": "high", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["MESH", "DIMENSION"], "recovery_strategies": ["minimal-repair", "measure-drift"],
    },
    "fdm-fit-calibration": {
        "lifecycle_roles": ["MEASURE", "PLAN", "REVERIFY"], "intents": ["fit", "clearance", "coupon"],
        "geometry_types": ["parametric"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["physical-measurement"], "output_artifacts": ["fit-coupon", "calibration-record"],
        "risk_level": "high", "estimated_cost": "medium", "expected_latency": "high", "failure_categories": ["DIMENSION", "SPECIFICATION"], "recovery_strategies": ["print-coupon", "scope-compensation"],
    },
    "print-failure-diagnosis": {
        "lifecycle_roles": ["DISCOVER", "DIAGNOSE", "REPAIR"], "intents": ["failure", "warping", "stringing"],
        "geometry_types": ["stl", "3mf"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["print-photo", "slice-report"], "output_artifacts": ["diagnosis", "experiment-plan"],
        "risk_level": "high", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["SLICER", "REASONING", "DIMENSION"], "recovery_strategies": ["discriminating-test", "compare-observation"],
    },
    "lithophane-generation": {
        "lifecycle_roles": ["BUILD", "VERIFY", "REVIEW"], "intents": ["lithophane", "photo", "backlit"],
        "geometry_types": ["mesh"], "manufacturing_methods": ["fdm", "render"],
        "required_tools": ["blender"], "required_services": ["blender_bridge"], "input_artifacts": ["reference-image", "part-spec"], "output_artifacts": ["stl", "3mf", "evidence-view"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["BLENDER", "MESH", "DIMENSION"], "recovery_strategies": ["error-diffusion", "add-buttress"],
    },
    "reinforcement-learning-cad": {
        "lifecycle_roles": ["PLAN", "MEASURE", "VERIFY"], "intents": ["reward", "reinforcement-learning", "orientation", "gym"],
        "geometry_types": ["mesh", "parametric"], "manufacturing_methods": ["fdm"],
        "required_tools": [], "required_services": [], "input_artifacts": ["mesh", "stl"], "output_artifacts": ["evaluation-report", "gate-result"],
        "risk_level": "medium", "estimated_cost": "medium", "expected_latency": "medium", "failure_categories": ["MESH", "DIMENSION"], "recovery_strategies": ["negative-fixture", "held-out-evaluation"],
    },
    "agy-customizations": {
        "lifecycle_roles": ["DEFINE", "PLAN"], "intents": ["customization", "skills", "rules", "plugins", "hooks", "mcp"],
        "geometry_types": [], "manufacturing_methods": [],
        "required_tools": [], "required_services": [], "input_artifacts": ["config"], "output_artifacts": ["config", "spec"],
        "risk_level": "low", "estimated_cost": "low", "expected_latency": "low", "failure_categories": ["SPECIFICATION"], "recovery_strategies": ["check-precedence"],
    },
    "antigravity-guide": {
        "lifecycle_roles": ["DISCOVER", "PLAN"], "intents": ["guide", "docs", "navigation", "cli", "ide", "sdk"],
        "geometry_types": [], "manufacturing_methods": [],
        "required_tools": [], "required_services": [], "input_artifacts": ["query"], "output_artifacts": ["docs-summary"],
        "risk_level": "low", "estimated_cost": "low", "expected_latency": "low", "failure_categories": ["SPECIFICATION"], "recovery_strategies": ["verify-reference"],
    },
}


def _frontmatter(skill_path: Path) -> Dict[str, str]:
    text = skill_path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}
    _, raw, _ = text.split("---", 2)
    values: Dict[str, str] = {}
    for line in raw.splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.+)$", line)
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


class CapabilityRegistry:
    """Discover all checked-in skills and classify them for one local task."""

    def __init__(self, capabilities: Iterable[Capability]):
        self._capabilities = {capability.skill_id: capability for capability in capabilities}

    @classmethod
    def discover(cls, repo_root: Path) -> "CapabilityRegistry":
        skill_root = Path(repo_root) / ".agents" / "skills"
        capabilities = []
        for skill_path in sorted(skill_root.glob("*/SKILL.md")):
            frontmatter = _frontmatter(skill_path)
            skill_id = frontmatter.get("name", skill_path.parent.name)
            defaults = dict(_DEFAULTS.get(skill_id, {}))
            if not defaults:
                defaults = {
                    "lifecycle_roles": [], "intents": [], "geometry_types": [], "manufacturing_methods": [],
                    "required_tools": [], "required_services": [], "input_artifacts": [], "output_artifacts": [],
                    "risk_level": "unknown", "estimated_cost": "unknown", "expected_latency": "unknown",
                    "failure_categories": [], "recovery_strategies": [],
                }
            configured_status = CapabilityStatus(defaults.pop("status", "active"))
            capabilities.append(
                Capability(skill_id=skill_id, status=configured_status, **defaults)
            )
        return cls(capabilities)

    def all(self) -> List[Capability]:
        return [self._capabilities[skill_id] for skill_id in sorted(self._capabilities)]

    def classify(self, snapshot: Dict[str, Any]) -> List[Capability]:
        binaries = snapshot.get("binaries", {})
        services = snapshot.get("services", {})
        classified: List[Capability] = []
        for source in self.all():
            data = source.to_dict()
            data.pop("schema_version", None)
            required_tools = data["required_tools"]
            required_services = data["required_services"]
            missing_tools = [name for name in required_tools if not binaries.get(name, {}).get("available")]
            missing_services = [name for name in required_services if not services.get(name, {}).get("available")]
            if missing_tools or missing_services:
                data["status"] = CapabilityStatus.UNAVAILABLE.value
                data["status_reason"] = "Missing: {0}".format(
                    ", ".join(missing_tools + missing_services)
                )
            classified.append(Capability.from_dict(data))
        return classified

    def select(
        self,
        snapshot: Dict[str, Any],
        intent: str,
        lifecycle_role: Optional[str] = None,
        trivial: bool = True,
    ) -> List[Capability]:
        """Select a smallest viable path; never invent an orchestration need."""
        candidates = [
            capability for capability in self.classify(snapshot)
            if capability.status == CapabilityStatus.ACTIVE and intent in capability.intents
        ]
        if lifecycle_role:
            role_matches = [item for item in candidates if lifecycle_role in item.lifecycle_roles]
            if role_matches:
                candidates = role_matches
        candidates.sort(key=lambda item: (item.estimated_cost, item.expected_latency, item.skill_id))
        if trivial:
            return candidates[:1]
        return candidates
