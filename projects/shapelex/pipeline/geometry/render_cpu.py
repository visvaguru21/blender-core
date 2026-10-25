#!/usr/bin/env python3
"""Render fixed-camera ShapeLex beauty, silhouette, and anchor evidence on CPU.

This geometry-locked renderer uses only the measured STL, a shared orthographic
camera, a flat technical material, and a triangle z-buffer. It is deterministic
and does not alter or rescale the source mesh.
"""
from __future__ import annotations
from flat_outline import flat_silhouette_ink

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
import trimesh

from render_passes import auxiliary_images, camera_basis, rasterize, check_auxiliary_content
from section_views import section_view
from model_anchors import named_world_anchors
from material_roles import FEATURE, PALETTE, shade_surface, visible_surface_points
from artifact_identity import require_current_geometry, render_record_is_current, stamp_render_record, verify_mesh_identity, write_json_if_changed

WIDTH, HEIGHT = 800, 600
DIRECTION = (1.0, -1.0, 1.0)  # true isometric: 45deg azimuth, 35.264deg elevation


def make_anchors(mesh: trimesh.Trimesh, brep_bounds: list[list[float]] | None = None, entry: dict | None = None) -> dict:
    """Build Blender-compatible fixed-camera projection metadata from bounds."""
    lower, upper = mesh.bounds.astype(np.float64)
    center = (lower + upper) * 0.5
    corners = np.asarray([
        (x, y, z)
        for x in (lower[0], upper[0])
        for y in (lower[1], upper[1])
        for z in (lower[2], upper[2])
    ], dtype=np.float64)
    direction = (0.0, 0.0, 1.0) if entry and entry.get("category") in {"section", "shape-2d"} else DIRECTION
    right, up, toward = camera_basis(direction)
    relative = corners - center
    x = relative @ right
    y = relative @ up
    aspect = WIDTH / HEIGHT
    ortho = max(float(x.max() - x.min()), float(y.max() - y.min()) * aspect) * 1.15
    if entry and entry.get("category") in {"section", "shape-2d"}:
        ortho = max(ortho, 40 * aspect * 1.15)
    if ortho <= 0:
        raise ValueError("Measured mesh has zero projected bounds")
    longest = float(np.max(upper - lower))
    camera_distance = longest * 3.2

    def project(point: np.ndarray) -> dict:
        rel = point - center
        view_x = float(rel @ right)
        view_y = float(rel @ up)
        depth = float(camera_distance - rel @ toward)
        return {
            "x": round(0.5 + view_x / ortho, 7),
            "y": round(0.5 - view_y / (ortho / aspect), 7),
            "depth": round(depth, 5),
            "worldMm": [round(float(v), 5) for v in point],
        }

    projected_corners = {
        f"bbox_corner_{i}": project(point) for i, point in enumerate(corners)
    }
    projected_dimensions = {}
    dimension_lower, dimension_upper = (
        np.asarray(brep_bounds, dtype=np.float64) if brep_bounds is not None
        else (lower, upper)
    )
    for axis, letter in enumerate("xyz"):
        if direction == (0.0, 0.0, 1.0) and letter == "z":
            continue  # stock length is perpendicular to this flat section view
        start = dimension_lower.copy()
        end = dimension_lower.copy()
        if letter == "x":
            start[2] = end[2] = dimension_upper[2]
        elif letter == "y":
            start[0] = end[0] = dimension_upper[0]
            start[2] = end[2] = dimension_upper[2]
        else:
            start[0] = end[0] = dimension_upper[0]
            start[1] = end[1] = dimension_lower[1]
        end[axis] = dimension_upper[axis]
        projected_dimensions[letter] = {
            "start": project(start), "end": project(end),
            "spanMm": round(float(dimension_upper[axis] - dimension_lower[axis]), 6),
        }

    named_world = named_world_anchors(entry) if entry else {}
    named_projected = {name: project(np.asarray(world, dtype=np.float64)) for name, world in named_world.items()}

    return {
        "units": "mm",
        "camera": {"type": "ORTHO", "direction": list(direction), "orthoScaleMm": ortho, "resolution": [WIDTH, HEIGHT]},
        "meshBoundsMm": [lower.tolist(), upper.tolist()],
        "meshDimensionsMm": [round(float(v), 6) for v in upper - lower],
        "projectedBBoxCornersNormalized": projected_corners,
        "namedProjectedAnchors": named_projected,
        "projectedBoundingDimensions": projected_dimensions,
    }


def beauty_image(mesh: trimesh.Trimesh, anchors: dict, record: dict | None = None,
                 line_image: Image.Image | None = None) -> tuple[Image.Image, Image.Image]:
    """Return an antialiased technical beauty render and transparent mask."""
    scale = 2
    depth, normals, _ = rasterize(mesh, anchors, (WIDTH * scale, HEIGHT * scale))
    depth_blocks = depth.reshape(HEIGHT, scale, WIDTH, scale).transpose(0, 2, 1, 3).reshape(HEIGHT, WIDTH, -1)
    near_sample = np.argmin(depth_blocks, axis=-1)
    visible_depth = np.take_along_axis(depth_blocks, near_sample[..., None], axis=-1)[..., 0]
    normal_blocks = normals.reshape(HEIGHT, scale, WIDTH, scale, 3).transpose(0, 2, 1, 3, 4).reshape(HEIGHT, WIDTH, -1, 3)
    visible_normals = np.take_along_axis(normal_blocks, near_sample[..., None, None], axis=-2)[..., 0, :]
    covered = np.isfinite(visible_depth)
    if not covered.any():
        raise ValueError("Projected CAD mesh did not cover any output pixels")

    points = visible_surface_points(visible_depth, near_sample, anchors, mesh.bounds, scale)
    colors, roles, method = shade_surface(record or {'id':'object', 'category':'solid'}, points,
                                          visible_normals[covered], mesh.bounds)
    rgb = np.empty((HEIGHT, WIDTH, 3), dtype=np.uint8)
    rgb[:] = (255, 255, 255)
    rgb[covered] = colors
    flat_outline = None
    if record and record.get('category') in {'section','shape-2d'}:
        flat_outline = flat_silhouette_ink(covered)
        rgb[flat_outline] = (31, 41, 55)
    elif line_image is not None:
        ink = Image.fromarray((np.asarray(line_image) < 100).astype(np.uint8) * 255)
        # The QA pass is deliberately thicker; erode it for the published
        # technical outline without changing the object silhouette.
        edge_pixels = (np.asarray(ink.filter(ImageFilter.MinFilter(3))) > 0)[covered]
        colored = rgb[covered]
        colored[edge_pixels] = (31, 41, 55)
        colored[edge_pixels & (roles == FEATURE)] = (194, 65, 12)
        rgb[covered] = colored
    # Coverage is measured from all four actual subpixels. Retain the nearest
    # sample for geometry identity, then soften only partially covered pixels.
    coverage_fraction = np.isfinite(depth).reshape(HEIGHT, scale, WIDTH, scale).mean(axis=(1, 3))
    candidates = np.flatnonzero((roles == FEATURE) & (coverage_fraction[covered] == 1))
    if candidates.size:
        pixels = np.argwhere(covered)[candidates]
        closest = np.argmin(np.sum((pixels - pixels.mean(axis=0))**2, axis=1))
        row, column = pixels[closest]
        index = candidates[closest]
        sample = near_sample[row, column]
        anchors['namedProjectedAnchors']['feature_focus'] = {
            'x': float((column * scale + sample % scale) / (WIDTH * scale - 1)),
            'y': float((row * scale + sample // scale) / (HEIGHT * scale - 1)),
            'depth': float(visible_depth[row, column]),
            'worldMm': [round(float(v), 6) for v in points[index]],
            'selection': 'Visible measured STL surface with named-feature material',
        }
    alpha = coverage_fraction[covered, None]
    rgb[covered] = np.rint(rgb[covered] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    if flat_outline is not None:
        # Keep the two-pixel technical outline dark after edge-coverage
        # antialiasing; otherwise partially covered silhouette pixels fade to
        # grey and leave discontinuities at sharp extrema.
        rgb[flat_outline] = (31, 41, 55)
    rgba = np.empty((HEIGHT, WIDTH, 4), dtype=np.uint8)
    rgba[:] = (255, 255, 255, 0)
    rgba[covered] = (255, 255, 255, 255)
    return Image.fromarray(rgb, "RGB"), Image.fromarray(rgba, "RGBA")


def render_entry(record: dict, root: Path) -> dict:
    model_root = root / record["id"]
    source_hash = verify_mesh_identity(record, model_root)
    mesh = trimesh.load(model_root / "final.stl", force="mesh")
    is_surface = record.get("geometryKind") == "open-surface"
    if not isinstance(mesh, trimesh.Trimesh) or mesh.is_empty:
        raise ValueError(f"{record['id']}: expected a nonempty measured STL")
    if is_surface:
        if mesh.is_watertight or not mesh.is_winding_consistent or not np.isfinite(mesh.area) or mesh.area <= 0:
            raise ValueError(f"{record['id']}: expected a finite, consistently oriented open-surface STL")
    elif not mesh.is_watertight:
        raise ValueError(f"{record['id']}: expected a watertight measured solid STL")
    anchors = make_anchors(mesh, record["brepBoundsMm"], record)
    anchors["sourceStlSha256"] = source_hash
    depth_image, line_image, cpu_mask = auxiliary_images(mesh, anchors)
    beauty, mask = beauty_image(mesh, anchors, record, line_image)
    section = section_view(mesh, record, anchors["namedProjectedAnchors"].get("feature_focus"))
    if section is not None:
        anchors["sectionView"] = section
    mask_alpha = np.asarray(mask.getchannel("A")) > 0
    intersection = np.logical_and(cpu_mask, mask_alpha).sum()
    union = np.logical_or(cpu_mask, mask_alpha).sum()
    mask_iou = float(intersection / union) if union else 0.0
    if mask_iou < 0.995:
        raise ValueError(f"{record['id']}: beauty and auxiliary projections disagree (IoU {mask_iou:.4f})")
    depth_levels = int(np.unique(np.asarray(depth_image)).size)
    line_ink_ratio = float(np.count_nonzero(np.asarray(line_image) < 100) / (WIDTH * HEIGHT))
    check_auxiliary_content(record, depth_levels, line_ink_ratio)
    render_root = model_root / "render"
    render_root.mkdir(parents=True, exist_ok=True)
    beauty.save(render_root / "beauty.png", optimize=True)
    mask.save(render_root / "mask.png", optimize=True)
    depth_image.save(render_root / "depth.png", optimize=True)
    line_image.save(render_root / "lineart.png", optimize=True)
    (render_root / "anchors.json").write_text(json.dumps(anchors, indent=2) + "\n", encoding="utf-8")
    rendered = {
        "id": record["id"], "image": "render/beauty.png", "mask": "render/mask.png",
        "anchors": "render/anchors.json", "lineart": "render/lineart.png", "depth": "render/depth.png",
        "dimensionsMm": anchors["meshDimensionsMm"], "camera": anchors["camera"],
        "renderer": "ShapeLex deterministic CPU z-buffer v1",
        "materialPaletteRgb": [list(color) for color in PALETTE],
        "materialClassification": "Measured STL surface positions; base dimensions and envelope planes determine stock and feature roles",
        "auxiliaryPasses": "Same-camera CPU z-buffer from final.stl",
        "auxiliaryPassChecks": {
            "beautyMaskIoU": round(mask_iou, 5),
            "depthGrayscaleLevels": depth_levels,
            "lineInkRatio": round(line_ink_ratio, 5),
        },
    }
    rendered = stamp_render_record(rendered, record, model_root, "cpu")
    write_json_if_changed(render_root / "record.json", rendered)
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--id", action="append", help="Render one entry id; repeatable")
    parser.add_argument("--pending-only", action="store_true", help="Render entries without accepted render evidence")
    args = parser.parse_args()
    geometry_root = args.root / "pipeline" / "output" / "geometry"
    manifest_path = geometry_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    geometry = {item["id"]: item for item in manifest["entries"]}
    existing = {
        item["id"]: item for item in manifest.get("renders", [])
        if item["id"] in geometry and render_record_is_current(item, geometry[item["id"]], geometry_root / item["id"])
    }
    requested = set(args.id or ())
    records = [item for item in manifest["entries"] if not requested or item["id"] in requested]
    if requested - {item["id"] for item in records}:
        raise ValueError(f"No measured CAD entries: {', '.join(sorted(requested - {item['id'] for item in records}))}")
    require_current_geometry(args.root, records)
    for record in records:
        if record["id"] in existing:
            continue
        try:
            recovered = json.loads((geometry_root / record["id"] / "render/record.json").read_text())
        except (OSError, ValueError):
            continue
        if recovered.get("id") == record["id"] and render_record_is_current(recovered, record, geometry_root / record["id"]):
            existing[record["id"]] = recovered
    if args.pending_only:
        records = [item for item in records if item["id"] not in existing]
    for record in records:
        existing[record["id"]] = render_entry(record, geometry_root)
        print(f"{record['id']}: fixed-camera beauty, mask, anchors, depth, and line art")
    manifest["renders"] = [existing[key] for key in sorted(existing)]
    manifest["renderPendingCount"] = max(0, len(manifest["entries"]) - len(manifest["renders"]))
    if records:
        manifest["renderSettings"] = {
            "engine": "ShapeLex deterministic CPU z-buffer v1",
            "resolution": [WIDTH, HEIGHT], "passes": ["beauty", "lineart", "depth", "mask"],
            "materialPaletteRgb": [list(color) for color in PALETTE], "camera": "fixed orthographic isometric; no geometry scaling",
            "auxiliaryPasses": "Same-camera CPU z-buffer from final.stl",
        }
    write_json_if_changed(manifest_path, manifest)
    print(f"Rendered {len(records)} CAD models; {manifest['renderPendingCount']} still pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
