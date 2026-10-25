"""Bounded five-channel diagnostic; deliberately not a printable color export."""

from __future__ import annotations

import base64
import io
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from .color_engine import decompose_cmykw_layers
from .optical_dsp import load_and_resample_image
from .project import _decode_source, FORMATS
from .spec import LithophaneSpec


def analyze_color_channels(source_data_url: str, spec_dict: dict) -> dict:
    raw, fmt = _decode_source(source_data_url)
    spec = LithophaneSpec.from_dict(spec_dict)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / f"source.{FORMATS[fmt][0]}"
        source.write_bytes(raw)
        preview_pitch = max(spec.width_mm, spec.height_mm) / 256
        rgb, _luminance = load_and_resample_image(
            source, spec.width_mm, spec.height_mm, preview_pitch,
            spec.aspect_mode, rotation_deg=spec.rotation_deg,
            mirror_horizontal=spec.mirror_horizontal,
        )
    layers = decompose_cmykw_layers(rgb, spec)
    channels = {}
    for name, values in layers.items():
        peak = max(float(np.max(values)), spec.layer_height_mm)
        display = np.rint(255 * np.clip(values / peak, 0, 1)).astype("uint8")
        output = io.BytesIO()
        Image.fromarray(display, mode="L").save(output, format="PNG")
        channels[name] = {
            "min_thickness_mm": float(np.min(values)),
            "max_thickness_mm": float(np.max(values)),
            "preview": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii"),
        }
    return {
        "status": "experimental_diagnostic_only",
        "channels": channels,
        "limitations": [
            "Five registered channel fields are candidates, not independently printable solids",
            "No measured spectral material model, body registration, or multi-material slicer mapping exists",
            "Do not print or advertise this diagnostic as a calibrated color lithophane",
        ],
    }
