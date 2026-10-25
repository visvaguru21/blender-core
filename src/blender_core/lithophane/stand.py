"""Separate, explicitly unqualified slotted stand for a flat lithophane panel."""

from __future__ import annotations

import math
from datetime import datetime, timezone
import numpy as np


def _triangulate_polygon(points: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear clipping for the eight-vertex concave stand cross-section."""
    remaining = list(range(len(points)))
    triangles = []

    def cross(a, b, c):
        ax, ay = points[a]
        bx, by = points[b]
        cx, cy = points[c]
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)

    while len(remaining) > 3:
        for position in range(len(remaining)):
            a = remaining[position - 1]
            b = remaining[position]
            c = remaining[(position + 1) % len(remaining)]
            if cross(a, b, c) <= 1e-9:
                continue
            if any(
                index not in (a, b, c) and
                cross(a, b, index) >= -1e-9 and
                cross(b, c, index) >= -1e-9 and
                cross(c, a, index) >= -1e-9
                for index in remaining
            ):
                continue
            triangles.append((a, b, c))
            del remaining[position]
            break
        else:
            raise ValueError("Stand cross-section could not be triangulated")
    triangles.append(tuple(remaining))
    return triangles


def make_panel_stand(
    panel_width_mm: float,
    measured_thickness_mm: float,
    *, total_clearance_mm: float = 0.5,
    depth_mm: float = 45.0,
    height_mm: float = 14.0,
    slot_depth_mm: float = 8.0,
    side_margin_mm: float = 8.0,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Extrude one closed U-slot solid; fit and tipping require a physical coupon."""
    values = (panel_width_mm, measured_thickness_mm, total_clearance_mm,
              depth_mm, height_mm, slot_depth_mm, side_margin_mm)
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in values):
        raise ValueError("Stand dimensions must be finite numbers")
    slot_width = measured_thickness_mm + total_clearance_mm
    if not (10 <= panel_width_mm <= 250 and 0.4 <= measured_thickness_mm <= 10 and
            0 <= total_clearance_mm <= 2 and 20 <= depth_mm <= 100 and
            8 <= height_mm <= 40 and 2 <= slot_depth_mm <= height_mm - 3 and
            3 <= side_margin_mm <= 30 and slot_width <= depth_mm - 12):
        raise ValueError("Stand dimensions are outside the supported fit envelope")
    length = panel_width_mm + 2 * side_margin_mm
    half_depth = depth_mm / 2
    half_slot = slot_width / 2
    floor = height_mm - slot_depth_mm
    # Ordered counterclockwise in the YZ plane; the notch is open at top.
    polygon = [
        (-half_depth, 0), (half_depth, 0), (half_depth, height_mm),
        (half_slot, height_mm), (half_slot, floor), (-half_slot, floor),
        (-half_slot, height_mm), (-half_depth, height_mm),
    ]
    cap = _triangulate_polygon(polygon)
    yz = np.asarray(polygon, dtype=np.float64)
    front = np.column_stack((np.full(len(yz), length), yz))
    back = np.column_stack((np.zeros(len(yz)), yz))
    vertices = np.vstack((front, back))
    n = len(polygon)
    faces: list[tuple[int, int, int]] = []
    for a, b, c in cap:
        faces.append((a, b, c))
        faces.append((n + a, n + c, n + b))
    for a in range(n):
        b = (a + 1) % n
        faces.append((a, n + a, b))
        faces.append((b, n + a, n + b))
    report = {
        "status": "geometry_candidate",
        "stand_length_mm": length,
        "stand_depth_mm": depth_mm,
        "stand_height_mm": height_mm,
        "slot_width_mm": slot_width,
        "slot_depth_mm": slot_depth_mm,
        "clearance_mm_total": total_clearance_mm,
        "limitations": [
            "Print a slot-fit coupon with the intended material and orientation",
            "Check tipping with the actual panel and base on its intended surface",
            "Do not use the stand near an open flame or unverified heat source",
        ],
    }
    return vertices, np.asarray(faces, dtype=np.int32), report


def lightbox_plan(*, led_to_panel_mm: float, diffuser: str, low_voltage_supply: str) -> dict:
    """Record an illumination concept without asserting fit or electrical safety."""
    if not isinstance(led_to_panel_mm, (int, float)) or not math.isfinite(led_to_panel_mm) or not 5 <= led_to_panel_mm <= 150:
        raise ValueError("LED-to-panel spacing must be 5–150 mm")
    if not isinstance(diffuser, str) or not diffuser.strip() or not isinstance(low_voltage_supply, str) or not low_voltage_supply.strip():
        raise ValueError("Describe the diffuser and low-voltage supply")
    return {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "unverified_lightbox_plan",
        "qualification": "planning checklist only; no electrical, thermal, or optical validation",
        "led_to_panel_mm": led_to_panel_mm,
        "diffuser": diffuser.strip(),
        "low_voltage_supply": low_voltage_supply.strip(),
        "checks": [
            "Use diffuse low-voltage LEDs; never use an open flame or candle",
            "Measure illumination uniformity and adjust LED spacing/diffusion",
            "Provide ventilation, cable routing, and service access",
            "Measure equilibrium enclosure and panel temperatures at intended ambient temperature",
            "Use suitable rated hardware and obtain electrical review for an assembled product",
        ],
    }
