"""
blender-core configuration and job ledger.

- Loads ~/.blender-core/profile.yaml (user overrides)
- Falls back to .agents/AGENTS.md defaults
- Writes artifacts/<task-id>/job.json for every build/slice/optimize run
"""

import os
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False


# ---- Defaults (from AGENTS.md) ----

DEFAULTS = {
    "printer": "Bambu Lab P1S",
    "nozzle_mm": 0.4,
    "bed_mm": [256, 256, 256],
    "bambu_studio_app": "/Applications/BambuStudio.app",
    "machine_profile": "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json",
    "clearances": {
        "screw_clearance_mm": 0.3,
        "press_fit_mm": 0.1,
        "sliding_fit_mm": 0.25,
    },
    "workspace_root": None,  # filled at runtime
    "artifacts_dir": "artifacts",
    "scratch_dir": "scratch",
}


def _repo_root() -> str:
    """Return repository root (assumes this file lives under src/blender_core)."""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _profile_path() -> str:
    """Path to user profile: ~/.blender-core/profile.yaml"""
    return os.path.expanduser(os.path.join("~", ".blender-core", "profile.yaml"))


def load_profile() -> Dict[str, Any]:
    """Load profile with fallbacks: user YAML → defaults."""
    cfg = dict(DEFAULTS)
    cfg["workspace_root"] = _repo_root()

    path = _profile_path()
    if os.path.exists(path):
        if not _HAS_YAML:
            # Warn but continue; user must install pyyaml to use overrides
            print(f"[config] Profile exists at {path} but pyyaml not installed; using defaults.")
            return cfg
        with open(path, "r", encoding="utf-8") as f:
            user = yaml.safe_load(f) or {}
        for k, v in user.items():
            if k in cfg:
                cfg[k] = v
    return cfg


PROFILE = load_profile()


def get_machine_profile_path() -> str:
    """Return absolute path to Bambu machine profile JSON."""
    return os.path.expanduser(PROFILE["machine_profile"])


def get_artifacts_dir(task_id: Optional[str] = None) -> str:
    """Return artifacts directory, optionally with task subfolder."""
    root = PROFILE["workspace_root"]
    base = os.path.join(root, PROFILE["artifacts_dir"])
    if task_id:
        return os.path.join(base, task_id)
    return base


def get_scratch_dir(sub: Optional[str] = None) -> str:
    """Return scratch directory, optionally with subfolder."""
    root = PROFILE["workspace_root"]
    base = os.path.join(root, PROFILE["scratch_dir"])
    if sub:
        return os.path.join(base, sub)
    return base


# ---- Job ledger ----


class JobLedger:
    """
    Writes and updates artifacts/<task_id>/job.json for a CAD/print task.

    Typical lifecycle:
      - new(task_id, stage="define")
      - update(stage="build", outputs={...}, qa={...})
      - update(stage="review", slicer_metrics={...} or optimization_report={...})
      - update(stage="ship")
    """

    def __init__(self, task_id: Optional[str] = None, stage: str = "define"):
        if task_id is None:
            task_id = f"task-{uuid.uuid4().hex[:8]}"
        self.task_id = task_id
        self.dir = get_artifacts_dir(task_id)
        self.path = os.path.join(self.dir, "job.json")
        self._data: Dict[str, Any] = {
            "task_id": task_id,
            "stage": stage,
            "template_id": None,
            "parameters": {},
            "backend": None,
            "inputs": [],
            "outputs": {},
            "qa": {},
            "slicer_metrics": None,
            "optimization_report": None,
            "warnings": [],
        }

    def ensure_dir(self) -> None:
        os.makedirs(self.dir, exist_ok=True)

    def write(self) -> None:
        self.ensure_dir()
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)

    def update(self, **kwargs) -> None:
        """Update fields and persist."""
        for k, v in kwargs.items():
            if k in self._data:
                self._data[k] = v
            else:
                # Allow arbitrary extensions but warn
                self._data["warnings"].append(f"Unknown job field: {k}")
        self.write()

    def load_existing(self) -> bool:
        """If job.json exists, load it. Return True if found."""
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                self._data = json.load(f)
            self.task_id = self._data.get("task_id", self.task_id)
            return True
        return False

    @property
    def data(self) -> Dict[str, Any]:
        return dict(self._data)
