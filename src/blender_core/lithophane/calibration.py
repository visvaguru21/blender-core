"""Step-wedge empirical calibration card generator and optical parameter solver."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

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
