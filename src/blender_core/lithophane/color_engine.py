"""Subtractive CMYKW color separation and multi-volume heightmap synthesis."""

from __future__ import annotations

from typing import Dict, Tuple
import numpy as np

from .filament_db import get_filament_profile
from .spec import LithophaneSpec


def decompose_cmykw_layers(
    rgb_grid: np.ndarray,
    spec: LithophaneSpec,
) -> Dict[str, np.ndarray]:
    """
    Decomposes an RGB image into five registered candidate thickness fields:
    'white', 'cyan', 'magenta', 'yellow', 'black'.

    In FDM subtractive lithophanes (e.g. Bambu CMYK kit):
    - White acts as the primary diffuser and luminance modulator (0.8mm - 2.4mm).
    - Cyan, Magenta, and Yellow are micro-color filter layers (0.08mm - 0.48mm)
      quantized to the printer's vertical layer height.

    Returns:
        dict with keys 'white', 'cyan', 'magenta', 'yellow', each mapping
        to an (H, W) float32 array of physical thickness in mm.
    """
    rows, cols, _ = rgb_grid.shape
    lh = spec.layer_height_mm

    # 1. Convert to linear sRGB
    rgb_linear = np.where(
        rgb_grid <= 0.04045,
        rgb_grid / 12.92,
        np.power(np.maximum(0.0, rgb_grid + 0.055) / 1.055, 2.4)
    )

    r = rgb_linear[:, :, 0]
    g = rgb_linear[:, :, 1]
    b = rgb_linear[:, :, 2]

    # 2. Subtractive primaries
    c = np.clip(1.0 - r, 0.0, 1.0)
    m = np.clip(1.0 - g, 0.0, 1.0)
    y = np.clip(1.0 - b, 0.0, 1.0)
    k = np.minimum(np.minimum(c, m), y)
    c, m, y = c - k, m - k, y - k

    # 3. Micro-color layer thickness mapping (quantized to layer height)
    max_color_layers = 5  # Up to 0.40mm at 0.08mm layer height
    max_color_thick = max_color_layers * lh

    thick_c = np.round((c * max_color_thick) / lh) * lh
    thick_m = np.round((m * max_color_thick) / lh) * lh
    thick_y = np.round((y * max_color_thick) / lh) * lh
    thick_k = np.round((k * max_color_thick) / lh) * lh

    # 4. White diffuser base thickness modulated by luminance
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    white_min = spec.white_base_thickness_mm
    white_max = max(white_min + 0.4, spec.max_thickness_mm - max_color_thick)
    
    # Invert luminance so darker pixels get thicker white diffusion
    thick_w = white_min + (1.0 - np.power(lum, 1.5)) * (white_max - white_min)
    thick_w = np.round(thick_w / lh) * lh

    return {
        "white": np.clip(thick_w, white_min, white_max).astype(np.float32),
        "cyan": np.clip(thick_c, 0.0, max_color_thick).astype(np.float32),
        "magenta": np.clip(thick_m, 0.0, max_color_thick).astype(np.float32),
        "yellow": np.clip(thick_y, 0.0, max_color_thick).astype(np.float32),
        "black": np.clip(thick_k, 0.0, max_color_thick).astype(np.float32),
    }
