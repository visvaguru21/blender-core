"""Evaluation metrics for controlled runtime benchmark runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class EvaluationSummary:
    recovery_rate: Optional[float]
    false_confidence_rate: Optional[float]
    human_intervention_rate: Optional[float]
    tool_efficiency: Optional[float]
    latency: Optional[float]
    regression_rate: Optional[float]
    repeated_action_rate: Optional[float]
    blocked_task_accuracy: Optional[float]
    total_runs: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "recovery_rate": self.recovery_rate,
            "false_confidence_rate": self.false_confidence_rate,
            "human_intervention_rate": self.human_intervention_rate,
            "tool_efficiency": self.tool_efficiency,
            "latency": self.latency,
            "regression_rate": self.regression_rate,
            "repeated_action_rate": self.repeated_action_rate,
            "blocked_task_accuracy": self.blocked_task_accuracy,
            "total_runs": self.total_runs,
        }


def _ratio(numerator: int, denominator: int) -> Optional[float]:
    return round(float(numerator) / denominator, 6) if denominator else None


def evaluate_runs(runs: Iterable[Dict[str, Any]]) -> EvaluationSummary:
    """Calculate plan-defined metrics from explicit, non-synthetic run facts.

    Each input record is a benchmark result.  Missing fields are excluded from
    the corresponding denominator, which prevents unavailable measurements
    from masquerading as zero-cost or successful results.
    """
    records = list(runs)
    recoverable = [item for item in records if item.get("recoverable")]
    claimed_ship = [item for item in records if item.get("claimed_ship")]
    intervention = [item for item in records if "human_intervention" in item]
    tool_rows = [item for item in records if "tool_actions" in item and "successful_tool_actions" in item]
    latency_rows = [item for item in records if item.get("latency_ms") is not None]
    regression_rows = [item for item in records if "regression" in item]
    action_rows = [item for item in records if "action_fingerprints" in item]
    blocked_rows = [item for item in records if "expected_blocked" in item and "actual_blocked" in item]

    action_count = sum(len(item["action_fingerprints"]) for item in action_rows)
    repeated_count = sum(
        len(item["action_fingerprints"]) - len(set(item["action_fingerprints"]))
        for item in action_rows
    )
    return EvaluationSummary(
        recovery_rate=_ratio(sum(bool(item.get("recovered")) for item in recoverable), len(recoverable)),
        false_confidence_rate=_ratio(
            sum(bool(item.get("gate_violation")) for item in claimed_ship), len(claimed_ship)
        ),
        human_intervention_rate=_ratio(sum(bool(item.get("human_intervention")) for item in intervention), len(intervention)),
        tool_efficiency=_ratio(
            sum(int(item["successful_tool_actions"]) for item in tool_rows),
            sum(int(item["tool_actions"]) for item in tool_rows),
        ),
        latency=(round(sum(float(item["latency_ms"]) for item in latency_rows) / len(latency_rows), 3) if latency_rows else None),
        regression_rate=_ratio(sum(bool(item.get("regression")) for item in regression_rows), len(regression_rows)),
        repeated_action_rate=_ratio(repeated_count, action_count),
        blocked_task_accuracy=_ratio(
            sum(item.get("expected_blocked") == item.get("actual_blocked") for item in blocked_rows), len(blocked_rows)
        ),
        total_runs=len(records),
    )
