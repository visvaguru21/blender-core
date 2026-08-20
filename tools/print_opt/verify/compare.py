"""Slicing Comparison & Closed-Loop Budget Verifier.

Computes baseline vs. optimized deltas, verifies budget compliance,
and generates structured optimization report metrics.
"""

from typing import Dict, Any, Optional


def compare_slice_runs(
    baseline_metrics: Dict[str, Any],
    optimized_metrics: Dict[str, Any],
    budget: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Compares baseline and optimized slicing metrics and validates budget compliance.

    :param baseline_metrics: Slice output dict from baseline project
    :param optimized_metrics: Slice output dict from optimized project
    :param budget: Dict with optional 'max_time_s' and 'max_filament_g'
    :return: Delta analysis dict with percentage reductions and budget pass/fail
    """
    budget = budget or {}

    t_base = float(baseline_metrics.get("print_time_seconds", 0.0))
    t_opt = float(optimized_metrics.get("print_time_seconds", 0.0))

    f_len_base = float(baseline_metrics.get("filament_length_mm", 0.0))
    f_len_opt = float(optimized_metrics.get("filament_length_mm", 0.0))

    f_wt_base = float(baseline_metrics.get("filament_weight_g", 0.0))
    f_wt_opt = float(optimized_metrics.get("filament_weight_g", 0.0))

    time_delta_s = round(t_opt - t_base, 2)
    time_pct = round(((t_opt - t_base) / max(0.01, t_base)) * 100.0, 2)

    filament_len_delta = round(f_len_opt - f_len_base, 2)
    filament_pct = round(((f_len_opt - f_len_base) / max(0.01, f_len_base)) * 100.0, 2) if f_len_base > 0 else 0.0

    filament_wt_delta = round(f_wt_opt - f_wt_base, 2)

    # Infill & wall time deltas
    infill_base = float(baseline_metrics.get("infill_time_seconds", 0.0))
    infill_opt = float(optimized_metrics.get("infill_time_seconds", 0.0))
    infill_delta_pct = round(((infill_opt - infill_base) / max(0.01, infill_base)) * 100.0, 2) if infill_base > 0 else 0.0

    wall_base = float(baseline_metrics.get("wall_time_seconds", 0.0))
    wall_opt = float(optimized_metrics.get("wall_time_seconds", 0.0))
    wall_delta_pct = round(((wall_opt - wall_base) / max(0.01, wall_base)) * 100.0, 2) if wall_base > 0 else 0.0

    # Budget checks
    budget_passed = True
    budget_checks = []

    max_time_s = budget.get("max_time_s")
    if max_time_s is not None:
        passed = t_opt <= max_time_s
        budget_checks.append({
            "constraint": "max_time_s",
            "threshold": max_time_s,
            "measured": t_opt,
            "status": "PASS" if passed else "FAIL"
        })
        if not passed:
            budget_passed = False

    max_filament_g = budget.get("max_filament_g")
    if max_filament_g is not None:
        passed = f_wt_opt <= max_filament_g
        budget_checks.append({
            "constraint": "max_filament_g",
            "threshold": max_filament_g,
            "measured": f_wt_opt,
            "status": "PASS" if passed else "FAIL"
        })
        if not passed:
            budget_passed = False

    return {
        "baseline": {
            "print_time_seconds": t_base,
            "print_time_formatted": baseline_metrics.get("print_time_formatted", ""),
            "filament_length_mm": f_len_base,
            "filament_weight_g": f_wt_base,
            "infill_time_seconds": infill_base,
            "wall_time_seconds": wall_base,
        },
        "optimized": {
            "print_time_seconds": t_opt,
            "print_time_formatted": optimized_metrics.get("print_time_formatted", ""),
            "filament_length_mm": f_len_opt,
            "filament_weight_g": f_wt_opt,
            "infill_time_seconds": infill_opt,
            "wall_time_seconds": wall_opt,
        },
        "delta": {
            "time_seconds": time_delta_s,
            "time_pct": time_pct,
            "filament_length_mm": filament_len_delta,
            "filament_pct": filament_pct,
            "filament_weight_g": filament_wt_delta,
            "infill_time_pct": infill_delta_pct,
            "wall_time_pct": wall_delta_pct,
        },
        "budget": {
            "status": "PASS" if budget_passed else "FAIL",
            "checks": budget_checks,
        },
        "is_time_reduced": bool(time_delta_s < 0),
        "is_material_reduced": bool(filament_len_delta < 0),
    }
