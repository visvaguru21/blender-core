"""
Phase T6 (correction half) - Bounded correction.

Permits **only** bounded corrections to a small, declared set of parameters:

* ``scale``            - overall pattern scale multiplier
* ``rotation``         - pattern rotation (degrees)
* ``phase_u`` / ``phase_v`` - offset / phase of the repeat
* ``seam_location``    - discrete seam choice
* ``mapping_param``    - a single scalar mapping parameter
* ``relief_amplitude`` - relief depth amplitude

Corrections are applied **one parameter at a time** via deterministic coordinate
descent (never a simultaneous random jitter of several parameters "until a render
looks better"). Iteration stays strictly within declared bounds and terminates
with either an *accepted* result or an explicit ``not_converged`` outcome.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from .pattern_spec import PatternSpec
from .surface_mapping import MappingPlan
from .pattern_applicator import AppliedState
from .pattern_validator import MeasuredValues, ValidationReport, validate_result

# The only correctable parameters. Anything else is out of scope for the fitter.
CORRECTABLE = (
    "scale",
    "rotation",
    "phase_u",
    "phase_v",
    "seam_location",
    "mapping_param",
    "relief_amplitude",
)

# A measurement callback: given the current correction dict, return the measured
# values *and* the (possibly updated) mapping plan for the corrected candidate.
MeasureFn = Callable[[Dict[str, float]], Tuple[MeasuredValues, MappingPlan]]


@dataclass
class CorrectionBounds:
    """Inclusive bounds and step for a single correctable parameter."""
    lo: float
    hi: float
    step: float

    def clamp(self, v: float) -> float:
        return max(self.lo, min(self.hi, v))


@dataclass
class FitOutcome:
    status: str                                   # "accepted" | "not_converged"
    accepted: bool
    corrections: Dict[str, float] = field(default_factory=dict)
    iterations: int = 0
    final_report: Optional[ValidationReport] = None
    history: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "accepted": self.accepted,
            "corrections": self.corrections,
            "iterations": self.iterations,
            "final_report": self.final_report.to_dict() if self.final_report else None,
            "history": self.history,
        }


class BoundedPatternFitter:
    """Coordinate-descent fitter over a *declared* set of bounded corrections."""

    def __init__(
        self,
        spec: PatternSpec,
        applied: AppliedState,
        measure_fn: MeasureFn,
        bounds: Dict[str, CorrectionBounds],
        render_diagnostics: Optional[Dict[str, Any]] = None,
        max_iterations: int = 20,
    ):
        for name in bounds:
            if name not in CORRECTABLE:
                raise ValueError(
                    f"'{name}' is not a correctable parameter; allowed: {CORRECTABLE}"
                )
        self.spec = spec
        self.applied = applied
        self.measure_fn = measure_fn
        self.bounds = bounds
        self.render_diagnostics = render_diagnostics or {}
        self.max_iterations = max_iterations
        # Initial corrections at neutral values (identity).
        self.corrections: Dict[str, float] = {
            name: _neutral(name) for name in bounds
        }

    def _evaluate(self, corrections: Dict[str, float]) -> ValidationReport:
        measured, mapping = self.measure_fn(corrections)
        return validate_result(
            self.spec, mapping, self.applied, measured,
            render_diagnostics=self.render_diagnostics,
        )

    @staticmethod
    def _score(report: ValidationReport) -> float:
        """Lower is better: number of failing metrics + normalised overshoot."""
        score = float(len(report.failed_metrics()))
        for m in report.metrics:
            if not m.passed and m.limit:
                score += min(1.0, abs(m.measured - m.limit) / (abs(m.limit) + 1e-9))
        return score

    def fit(self) -> FitOutcome:
        iters = 0
        report = self._evaluate(self.corrections)
        best_score = self._score(report)
        history: List[Dict[str, Any]] = [{
            "iteration": 0, "corrections": dict(self.corrections),
            "score": round(best_score, 4), "accepted": report.accepted,
        }]

        if report.accepted:
            return FitOutcome("accepted", True, dict(self.corrections), 0, report, history)

        # Coordinate descent: adjust exactly ONE parameter per step.
        while iters < self.max_iterations and not report.accepted:
            improved = False
            for name, b in self.bounds.items():
                for direction in (+1.0, -1.0):
                    iters += 1
                    if iters > self.max_iterations:
                        break
                    trial = dict(self.corrections)
                    trial[name] = b.clamp(trial[name] + direction * b.step)
                    if trial[name] == self.corrections[name]:
                        continue  # already at bound in this direction
                    trial_report = self._evaluate(trial)
                    trial_score = self._score(trial_report)
                    history.append({
                        "iteration": iters, "param": name,
                        "corrections": dict(trial), "score": round(trial_score, 4),
                        "accepted": trial_report.accepted,
                    })
                    if trial_report.accepted or trial_score < best_score - 1e-9:
                        self.corrections = trial
                        report = trial_report
                        best_score = trial_score
                        improved = True
                        break
                if report.accepted or improved:
                    break
            if not improved:
                break  # no single-parameter move improves the result

        status = "accepted" if report.accepted else "not_converged"
        return FitOutcome(status, report.accepted, dict(self.corrections),
                          iters, report, history)


def _neutral(name: str) -> float:
    if name == "scale":
        return 1.0
    return 0.0
