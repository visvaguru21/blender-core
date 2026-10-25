"""Finite, zero-thickness CAD surface patches for the surface vocabulary."""
from __future__ import annotations

import math

import numpy as np
from build123d import Edge, Face

from additional_surfaces import ADDITIONAL_SURFACE_VARIANTS, build_additional_surface

SURFACE_VARIANTS = {"ruled", "helicoid", "paraboloid", "saddle"} | ADDITIONAL_SURFACE_VARIANTS


def build_surface(entry: dict, p: dict):
    """Build a bounded, open face whose authored parameters control the surface."""
    variant = entry["variant"]
    if variant in ADDITIONAL_SURFACE_VARIANTS:
        return build_additional_surface(entry, p)
    if variant == "ruled":
        width, height = p["width"], p["height"]
        x_values = np.linspace(-width / 2, width / 2, 9)
        amplitude = height / 4
        first = Edge.make_spline([
            (x, -height / 2, amplitude * math.sin(math.pi * x / width))
            for x in x_values
        ])
        second = Edge.make_spline([
            (x, height / 2, -amplitude * math.sin(math.pi * x / width))
            for x in x_values
        ])
        face = Face.make_surface_from_curves(first, second)
        return face, {**p, "surface kind": "ruled", "boundary curve samples": 9}

    if variant == "helicoid":
        radius, turns = p["radius"], p["turns"]
        if radius <= 0 or turns <= 0:
            raise ValueError(f"{entry['id']}: helicoid radius and turns must be positive")
        axial_lead = 20.0  # fixed sample fixture; radius and turn count are authored inputs
        angular_steps = max(32, math.ceil(48 * turns))
        radial_steps = max(4, math.ceil(radius / 4))
        grid = []
        for radial_index in range(radial_steps + 1):
            r = radius * radial_index / radial_steps
            row = []
            for angular_index in range(angular_steps + 1):
                theta = 2 * math.pi * turns * angular_index / angular_steps
                row.append((r * math.cos(theta), r * math.sin(theta), axial_lead * theta / (2 * math.pi)))
            grid.append(row)
        face = Face.make_surface_from_array_of_points(grid, tol=0.001, min_deg=1, max_deg=3)
        return face, {**p, "surface kind": "helicoid", "fixture axial lead": axial_lead,
                      "fixture height": axial_lead * turns, "angular samples": angular_steps + 1,
                      "radial samples": radial_steps + 1}

    if variant == "paraboloid":
        diameter, depth = p["diameter"], p["depth"]
        if diameter <= 0 or depth <= 0:
            raise ValueError(f"{entry['id']}: paraboloid diameter and depth must be positive")
        radius = diameter / 2
        radial_steps, angular_steps = 8, 32
        grid = []
        for radial_index in range(radial_steps + 1):
            r = radius * radial_index / radial_steps
            row = []
            for angular_index in range(angular_steps + 1):
                theta = 2 * math.pi * angular_index / angular_steps
                row.append((r * math.cos(theta), r * math.sin(theta), depth * (r / radius) ** 2))
            grid.append(row)
        face = Face.make_surface_from_array_of_points(grid, tol=0.001, min_deg=1, max_deg=3)
        return face, {**p, "surface kind": "paraboloid", "radial samples": radial_steps + 1,
                      "angular samples": angular_steps + 1}

    if variant == "saddle":
        width, rise = p["width"], p["rise"]
        if width <= 0 or rise <= 0:
            raise ValueError(f"{entry['id']}: saddle width and rise must be positive")
        coordinates = np.linspace(-width / 2, width / 2, 9)
        grid = [[(x, y, 4 * rise * x * y / width**2) for x in coordinates] for y in coordinates]
        face = Face.make_surface_from_array_of_points(grid, tol=0.001, min_deg=1, max_deg=3)
        return face, {**p, "surface kind": "hyperbolic paraboloid", "control grid": "9 x 9"}

    raise ValueError(f"No reviewed surface builder for {entry['id']} ({variant})")
