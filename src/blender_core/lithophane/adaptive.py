"""Conforming axis-adaptive sampling with an explicit thickness-error bound."""

from __future__ import annotations

import numpy as np


def _keep_indices(values: np.ndarray, tolerance: float) -> np.ndarray:
    """Choose shared grid lines, avoiding T-junctions between neighboring cells."""
    count = values.shape[1]
    keep = {0, count - 1}
    pending = [(0, count - 1)]
    while pending:
        first, last = pending.pop()
        if last - first <= 1:
            continue
        positions = np.arange(first + 1, last)
        fraction = (positions - first) / (last - first)
        expected = values[:, first, None] * (1 - fraction) + values[:, last, None] * fraction
        error = np.max(np.abs(values[:, first + 1:last] - expected), axis=0)
        if float(np.max(error)) > tolerance:
            # A balanced split bounds worst-case work even for noisy photos.
            split = (first + last) // 2
            keep.add(split)
            pending.extend(((first, split), (split, last)))
    return np.asarray(sorted(keep), dtype=np.int32)


def sample_conforming_grid(field: np.ndarray, max_thickness_error_mm: float, *, preserve_columns: bool = False):
    """Return shared rows/columns; fall back to uniform if reconstruction exceeds bound."""
    field = np.asarray(field, dtype=np.float32)
    if field.ndim != 2 or min(field.shape) < 2 or not np.all(np.isfinite(field)):
        raise ValueError("Adaptive input must be a finite 2D thickness field")
    if not 0.005 <= max_thickness_error_mm <= 0.1:
        raise ValueError("Adaptive thickness error must be 0.005–0.1 mm")
    rows = _keep_indices(field.T, max_thickness_error_mm / 2)
    # Arc columns also describe the panel's curvature. Removing them would
    # flatten the silhouette even when the thickness field is constant.
    cols = (np.arange(field.shape[1], dtype=np.int32) if preserve_columns else
            _keep_indices(field[rows], max_thickness_error_mm / 2))
    sampled = field[np.ix_(rows, cols)]
    # Match the exported triangles after the mesh generator mirrors columns.
    # Bilinear interpolation can hide a saddle's error across that diagonal.
    row_positions = np.arange(field.shape[0])
    column_positions = np.arange(field.shape[1])
    ri = np.clip(np.searchsorted(rows, row_positions, side="right") - 1, 0, len(rows) - 2)
    ci = np.clip(np.searchsorted(cols, column_positions, side="right") - 1, 0, len(cols) - 2)
    fr = ((row_positions - rows[ri]) / (rows[ri + 1] - rows[ri]))[:, None]
    fc = ((column_positions - cols[ci]) / (cols[ci + 1] - cols[ci]))[None, :]
    a = sampled[ri[:, None], ci[None, :]]
    b = sampled[ri[:, None], ci[None, :] + 1]
    c = sampled[ri[:, None] + 1, ci[None, :]]
    d = sampled[ri[:, None] + 1, ci[None, :] + 1]
    reconstructed = np.where(fr <= fc,
                             a * (1 - fc) + b * (fc - fr) + d * fr,
                             a * (1 - fr) + c * (fr - fc) + d * fc)
    maximum_error = float(np.max(np.abs(field - reconstructed)))
    if maximum_error > max_thickness_error_mm + 1e-6:
        rows = np.arange(field.shape[0], dtype=np.int32)
        cols = np.arange(field.shape[1], dtype=np.int32)
        sampled = field
        maximum_error = 0.0
    return sampled, rows, cols, {
        "status": "PASS",
        "method": "shared_axis_lines",
        "uniform_points": int(field.size),
        "adaptive_points": int(sampled.size),
        "maximum_reconstructed_thickness_error_mm": maximum_error,
        "requested_error_limit_mm": max_thickness_error_mm,
        "columns_preserved": preserve_columns,
        "note": "Axis-adaptive grid keeps shared vertices; optical/physical detail still needs comparison",
    }
