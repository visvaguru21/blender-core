"""Step-wedge empirical calibration card generator and optical parameter solver."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from datetime import datetime, timezone

import numpy as np

from .slicer_bambu import export_binary_stl


def generate_step_wedge_card(
    step_thicknesses: Optional[List[float]] = None,
    step_width_mm: float = 12.0,
    card_height_mm: float = 30.0,
    border_mm: float = 2.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates an 8-step calibration wedge (0.4mm - 3.2mm in 0.4mm steps).
    Printing this quick card and measuring transmission on a uniform light pad
    allows solving the exact extinction coefficient (mu) for any new filament spool.
    """
    if step_thicknesses is None:
        step_thicknesses = [0.4, 0.8, 1.2, 1.6, 2.0, 2.4, 2.8, 3.2]

    num_steps = len(step_thicknesses)
    total_width = num_steps * step_width_mm

    # Build height grid
    cols_per_step = 10
    total_cols = num_steps * cols_per_step
    rows = 25

    grid = np.zeros((rows, total_cols), dtype=np.float64)
    for i, t in enumerate(step_thicknesses):
        c_start = i * cols_per_step
        c_end = (i + 1) * cols_per_step
        grid[:, c_start:c_end] = t

    # Apply solid perimeter border
    b_rows = max(1, int(round(rows * (border_mm / card_height_mm))))
    b_cols = max(1, int(round(total_cols * (border_mm / total_width))))
    max_t = max(step_thicknesses)
    grid[0:b_rows, :] = max_t
    grid[rows - b_rows:rows, :] = max_t
    grid[:, 0:b_cols] = max_t
    grid[:, total_cols - b_cols:total_cols] = max_t
    # From the relief side (+Y), screen-right is -X. Match the main panel's
    # visual convention so patch thickness increases left to right.
    grid = np.fliplr(grid)

    # Build 2-manifold mesh: standing on bed Z=0
    x_coords = np.linspace(0.0, total_width, total_cols)
    z_coords = np.linspace(card_height_mm, 0.0, rows)
    x_grid, z_grid = np.meshgrid(x_coords, z_coords)

    v_front = np.stack([x_grid, grid, z_grid], axis=-1).reshape(-1, 3)
    v_back = np.stack([x_grid, np.zeros_like(x_grid), z_grid], axis=-1).reshape(-1, 3)

    num_verts = rows * total_cols
    vertices = np.vstack([v_front, v_back])

    from .mesh_engine import _build_grid_quad_faces
    # The shared helper's planar orientation points inward for this XYZ datum.
    faces = _build_grid_quad_faces(rows, total_cols, 0, num_verts)[:, [0, 2, 1]]

    return vertices, faces


def solve_extinction_coefficient(
    measured_intensities: List[float],
    step_thicknesses: Optional[List[float]] = None,
) -> Dict[str, float]:
    """
    Fits empirical Beer-Lambert transmission decay:
    I(t) = I_0 * exp(-mu * t)
    ln(I) = ln(I_0) - mu * t
    """
    if step_thicknesses is None:
        step_thicknesses = [0.4, 0.8, 1.2, 1.6, 2.0, 2.4, 2.8, 3.2]

    if len(measured_intensities) != len(step_thicknesses):
        raise ValueError("Measured intensities count must match step thicknesses count")

    t_arr = np.array(step_thicknesses, dtype=np.float64)
    i_arr = np.clip(np.array(measured_intensities, dtype=np.float64), 1e-4, 1.0)

    y = np.log(i_arr)
    # Linear regression: y = slope * t + intercept -> slope = -mu
    coeffs = np.polyfit(t_arr, y, deg=1)
    slope, intercept = coeffs[0], coeffs[1]

    mu = max(0.1, -slope)
    i_0 = math.exp(intercept)

    # Calculate optimal recommended bounds
    # t_min: thickness where transmission drops to ~80% of max
    # t_max: thickness where transmission drops to ~5%
    rec_t_min = max(0.6, round(-math.log(0.85) / mu, 2))
    rec_t_max = max(rec_t_min + 1.0, round(-math.log(0.04) / mu, 2))

    return {
        "extinction_coeff_mu": round(float(mu), 3),
        "i_0_fitted": round(float(i_0), 3),
        "recommended_t_min": float(rec_t_min),
        "recommended_t_max": float(rec_t_max),
    }


def export_calibration_card_stl(
    output_path: Union[str, Path],
) -> Path:
    """Generates and exports the standard 8-step calibration wedge STL."""
    verts, faces = generate_step_wedge_card()
    return export_binary_stl(verts, faces, output_path)


def _isotonic_decreasing(values: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Pool adjacent violations while keeping transmission nonincreasing."""
    blocks: list[tuple[int, int, float, float]] = []
    for index, (value, weight) in enumerate(zip(values, weights)):
        blocks.append((index, index + 1, float(value * weight), float(weight)))
        while len(blocks) >= 2 and blocks[-2][2] / blocks[-2][3] < blocks[-1][2] / blocks[-1][3]:
            right = blocks.pop()
            left = blocks.pop()
            blocks.append((left[0], right[1], left[2] + right[2], left[3] + right[3]))
    fitted = np.empty_like(values, dtype=np.float64)
    for start, end, total, weight in blocks:
        fitted[start:end] = total / weight
    return fitted


def build_calibration_profile(
    measured_thickness_mm: List[float],
    light_readings: List[Union[float, List[float]]],
    dark_reference: float,
    open_reference: float,
    process: Dict[str, object],
) -> Dict[str, object]:
    """Normalize repeat measurements and fit an empirical monotone transmission LUT."""
    thickness = np.asarray(measured_thickness_mm, dtype=np.float64)
    if thickness.ndim != 1 or not 8 <= len(thickness) <= 24 or not np.all(np.isfinite(thickness)):
        raise ValueError("Calibration needs 8–24 finite measured thicknesses")
    if np.any(thickness < 0.4) or np.any(np.diff(thickness) <= 0):
        raise ValueError("Measured thicknesses must increase and stay at least 0.4 mm")
    if len(light_readings) != len(thickness):
        raise ValueError("Each thickness needs light readings")
    if not all(math.isfinite(float(v)) for v in (dark_reference, open_reference)) or open_reference <= dark_reference:
        raise ValueError("Open-light reference must exceed the dark reference")
    normalized: list[float] = []
    uncertainty: list[float] = []
    weights: list[float] = []
    for readings in light_readings:
        values = np.asarray(readings if isinstance(readings, list) else [readings], dtype=np.float64)
        if len(values) == 0 or len(values) > 20 or not np.all(np.isfinite(values)):
            raise ValueError("Each patch needs 1–20 finite readings")
        samples = (values - dark_reference) / (open_reference - dark_reference)
        if np.any(samples <= 0) or np.any(samples >= 1):
            raise ValueError("Patch readings must lie strictly between dark and open references")
        normalized.append(float(np.mean(samples)))
        uncertainty.append(float(np.std(samples, ddof=1)) if len(samples) > 1 else 0.0)
        weights.append(float(len(samples)))
    values = np.asarray(normalized)
    fitted = _isotonic_decreasing(values, np.asarray(weights))
    if fitted[0] - fitted[-1] < 0.05:
        raise ValueError("Measured transmission contrast is too small for calibration")
    residual = float(np.max(np.abs(values - fitted)))
    if residual > 0.10:
        raise ValueError("Light readings are too non-monotonic; repeat the measurements")
    process = dict(process or {})
    required = ("material", "printer", "nozzle_mm", "extrusion_width_mm", "layer_height_mm",
                "orientation", "solid_cross_section", "flow_multiplier", "light", "diffuser")
    missing = [field for field in required if process.get(field) in (None, "")]
    if missing:
        raise ValueError("Calibration process is missing: " + ", ".join(missing))
    for field in ("nozzle_mm", "extrusion_width_mm", "layer_height_mm", "flow_multiplier"):
        value = process[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value <= 0:
            raise ValueError(f"Calibration {field} must be a positive finite number")
    return {
        "version": 1,
        "status": "user_calibrated",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "measured_thickness_mm": thickness.tolist(),
        "raw_relative_transmission": values.tolist(),
        "fitted_relative_transmission": fitted.tolist(),
        "reading_stddev": uncertainty,
        "max_fit_residual": residual,
        "dark_reference": float(dark_reference),
        "open_reference": float(open_reference),
        "light_readings": light_readings,
        "process": process,
    }


def validate_calibration_profile(profile: Dict[str, object]) -> None:
    if not isinstance(profile, dict) or profile.get("version") != 1 or profile.get("status") != "user_calibrated":
        raise ValueError("Unsupported calibration profile")
    thickness = np.asarray(profile.get("measured_thickness_mm"), dtype=np.float64)
    transmission = np.asarray(profile.get("fitted_relative_transmission"), dtype=np.float64)
    if thickness.ndim != 1 or transmission.shape != thickness.shape or not 8 <= len(thickness) <= 24:
        raise ValueError("Calibration curve has an invalid sample count")
    if not np.all(np.isfinite(thickness)) or not np.all(np.isfinite(transmission)):
        raise ValueError("Calibration curve contains non-finite values")
    if np.any(np.diff(thickness) <= 0) or np.any(np.diff(transmission) > 1e-8):
        raise ValueError("Calibration curve is not monotone")
    if np.any(transmission <= 0) or np.any(transmission >= 1):
        raise ValueError("Calibration transmission must be in (0, 1)")
    process = profile.get("process")
    if not isinstance(process, dict) or not process.get("material") or not process.get("printer") or not process.get("layer_height_mm") or not process.get("nozzle_mm"):
        raise ValueError("Calibration process metadata is missing")


def calibrated_transmission(thickness_mm: np.ndarray, profile: Dict[str, object]) -> np.ndarray:
    validate_calibration_profile(profile)
    return np.interp(
        thickness_mm,
        profile["measured_thickness_mm"],
        profile["fitted_relative_transmission"],
    )


def map_luminance_with_calibration(
    luminance: np.ndarray, profile: Dict[str, object],
    t_min: float, t_max: float, gamma: float,
) -> np.ndarray:
    validate_calibration_profile(profile)
    thickness = np.asarray(profile["measured_thickness_mm"], dtype=np.float64)
    fitted = np.asarray(profile["fitted_relative_transmission"], dtype=np.float64)
    if t_min < thickness[0] or t_max > thickness[-1]:
        raise ValueError("Selected thickness range exceeds the measured calibration range")
    target_dark = float(np.interp(t_max, thickness, fitted))
    target_bright = float(np.interp(t_min, thickness, fitted))
    if target_bright - target_dark < 0.02:
        raise ValueError("Selected calibrated thickness range has too little measured contrast")
    target = target_dark + np.power(np.clip(luminance, 0, 1), gamma) * (target_bright - target_dark)
    unique_transmission, inverse = np.unique(fitted[::-1], return_inverse=True)
    grouped_thickness = np.bincount(inverse, weights=thickness[::-1]) / np.bincount(inverse)
    mapped = np.interp(target, unique_transmission, grouped_thickness)
    return np.clip(mapped, t_min, t_max).astype(np.float32)


def generate_tone_verification_mesh(spec):
    """Make 12 gray patches using the same optical mapping as the photo panel."""
    from dataclasses import replace
    from .mesh_engine import generate_flat_mesh
    from .spec import MountType
    from .filament_db import get_filament_profile
    from .optical_dsp import apply_beer_lambert_mapping

    tones = np.linspace(0.0, 1.0, 12, dtype=np.float32)
    luminance = np.tile(np.repeat(tones, 10), (30, 1))
    if spec.calibration_profile:
        thickness = map_luminance_with_calibration(
            luminance, spec.calibration_profile,
            spec.min_thickness_mm, spec.max_thickness_mm, spec.optical_gamma,
        )
    else:
        filament = get_filament_profile(spec.filament_id, strict=True)
        thickness = apply_beer_lambert_mapping(
            luminance, filament.extinction_coeff_mu,
            spec.min_thickness_mm, spec.max_thickness_mm, spec.optical_gamma,
        )
    coupon_spec = replace(
        spec, width_mm=120.0, height_mm=30.0, mount_type=MountType.NONE,
        border_width_mm=0.0, lamp_adapter_id=None,
    )
    return generate_flat_mesh(thickness, coupon_spec)
