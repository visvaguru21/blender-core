#!/usr/bin/env python3
"""Generate geometry-locked depth and line-art passes from measured STL meshes.

This CPU rasterizer uses the exact orthographic camera recorded by the Blender
renderer. It is also a reproducible fallback for auxiliary passes when Blender
cannot start on a host; it never replaces the beauty render or silhouette mask.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
import trimesh
from section_views import section_view
from artifact_identity import file_sha256, render_record_is_current, renderer_source_sha256, stamp_render_record, verify_mesh_identity, write_json_if_changed


def camera_basis(direction=(1.0, -1.0, 1.0)):
    toward_camera = np.asarray(direction, dtype=np.float64)
    toward_camera /= np.linalg.norm(toward_camera)
    if abs(toward_camera[2]) > 1 - 1e-10:
        right = np.asarray((1.0, 0.0, 0.0))
        up = np.cross(toward_camera, right)
        return right, up, toward_camera
    right = np.cross((0.0, 0.0, 1.0), toward_camera)
    right /= np.linalg.norm(right)
    up = np.cross(toward_camera, right)
    return right, up, toward_camera


def check_auxiliary_content(entry, depth_levels, line_ink_ratio):
    # A principal section view is intentionally a constant-depth end face.
    # It still needs foreground depth, a background and visible outline ink.
    depth_valid = depth_levels == 2 if entry.get('category') in {'section', 'shape-2d'} else depth_levels >= 32
    if not depth_valid or line_ink_ratio < .001:
        raise ValueError(f"{entry['id']}: generated depth or line-art pass is blank or incompatible with its view")


def rasterize(mesh: trimesh.Trimesh, anchors: dict, resolution: tuple[int, int] | None = None):
    """Return camera-space depth and face-normal buffers using a triangle z-buffer."""
    camera = anchors["camera"]
    width, height = resolution or tuple(camera["resolution"])
    camera_width = float(camera["orthoScaleMm"])
    camera_height = camera_width / (width / height)
    lower, upper = mesh.bounds.astype(np.float64)
    center = (lower + upper) * 0.5
    longest = float(np.max(upper - lower))
    right, up, toward_camera = camera_basis(camera["direction"])
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    relative = vertices - center
    screen_x = (relative @ right) / camera_width + 0.5
    screen_y = 0.5 - (relative @ up) / camera_height
    px = screen_x * (width - 1)
    py = screen_y * (height - 1)
    camera_distance = longest * 3.2
    vertex_depth = camera_distance - relative @ toward_camera

    z_buffer = np.full((height, width), np.inf, dtype=np.float32)
    normal_buffer = np.zeros((height, width, 3), dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    for face_index, face in enumerate(faces):
        xs = px[face]
        ys = py[face]
        x0 = max(0, int(np.ceil(xs.min())))
        x1 = min(width - 1, int(np.floor(xs.max())))
        y0 = max(0, int(np.ceil(ys.min())))
        y1 = min(height - 1, int(np.floor(ys.max())))
        if x0 > x1 or y0 > y1:
            continue
        ax, ay = xs[0], ys[0]
        bx, by = xs[1], ys[1]
        cx, cy = xs[2], ys[2]
        denominator = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(denominator) < 1e-9:
            continue
        grid_x, grid_y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w0 = ((by - cy) * (grid_x - cx) + (cx - bx) * (grid_y - cy)) / denominator
        w1 = ((cy - ay) * (grid_x - cx) + (ax - cx) * (grid_y - cy)) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        interpolated = (w0 * vertex_depth[face[0]] + w1 * vertex_depth[face[1]] + w2 * vertex_depth[face[2]])
        depth_view = z_buffer[y0:y1 + 1, x0:x1 + 1]
        visible = inside & (interpolated < depth_view)
        if not visible.any():
            continue
        depth_view[visible] = interpolated[visible]
        normal_view = normal_buffer[y0:y1 + 1, x0:x1 + 1]
        normal_view[visible] = normals[face_index]
    return z_buffer, normal_buffer, longest


def auxiliary_images(mesh: trimesh.Trimesh, anchors: dict):
    width, height = tuple(anchors["camera"]["resolution"])
    supersample = 2
    high_depth, high_normals, longest = rasterize(mesh, anchors, (width * supersample, height * supersample))
    # Keep the nearest visible sample in each output pixel. This preserves thin
    # tube silhouettes while reducing the auxiliary images to the beauty size.
    depth_blocks = high_depth.reshape(height, supersample, width, supersample).transpose(0, 2, 1, 3).reshape(height, width, -1)
    nearest_sample = np.argmin(depth_blocks, axis=-1)
    z_buffer = np.take_along_axis(depth_blocks, nearest_sample[..., None], axis=-1)[..., 0]
    normal_blocks = high_normals.reshape(height, supersample, width, supersample, 3).transpose(0, 2, 1, 3, 4).reshape(height, width, -1, 3)
    normals = np.take_along_axis(normal_blocks, nearest_sample[..., None, None], axis=-2)[..., 0, :]
    valid = np.isfinite(z_buffer)
    if not valid.any():
        raise ValueError("Projected CAD mesh did not cover any output pixels")
    camera_distance = longest * 3.2
    normalized_depth = np.zeros(z_buffer.shape, dtype=np.uint8)
    # Preserve relative depth within a model while reserving black for the
    # background. The numeric depth is still derived from millimetre geometry.
    near = float(z_buffer[valid].min())
    far = float(z_buffer[valid].max())
    if far - near < 1e-8:
        normalized_depth[valid] = 255
    else:
        normalized_depth[valid] = np.clip((far - z_buffer[valid]) / (far - near) * 255, 0, 255).astype(np.uint8)

    # Mark silhouette, depth discontinuities and visible facet/crease changes.
    depth_threshold = max(longest * 0.004, 0.04)
    normal_cosine_threshold = float(np.cos(np.deg2rad(32)))
    # Compare neighbouring rays after removing the depth change predicted by
    # their actual surface planes. Raw depth differences create false broad
    # outlines on continuous surfaces viewed at a shallow angle.
    right, up, toward = camera_basis(anchors["camera"]["direction"])
    normal_x, normal_y, normal_z = normals @ right, normals @ up, normals @ toward
    rows, columns = np.indices(valid.shape)
    sample_x = columns * supersample + nearest_sample % supersample
    sample_y = rows * supersample + nearest_sample // supersample
    camera_width = anchors["camera"]["orthoScaleMm"]
    camera_height = camera_width * height / width
    edges = np.zeros(valid.shape, dtype=bool)
    for dy, dx in ((0, 1), (1, 0)):
        first = (slice(None, -dy or None), slice(None, -dx or None))
        second = (slice(dy or None, None), slice(dx or None, None))
        valid_pair = valid[first] & valid[second]
        view_dx = (sample_x[second] - sample_x[first]) * camera_width / (width * supersample - 1)
        view_dy = -(sample_y[second] - sample_y[first]) * camera_height / (height * supersample - 1)
        with np.errstate(invalid="ignore", divide="ignore"):
            z_delta = z_buffer[second] - z_buffer[first]
            predicted_first = (normal_x[first] * view_dx + normal_y[first] * view_dy) / normal_z[first]
            predicted_second = (normal_x[second] * view_dx + normal_y[second] * view_dy) / normal_z[second]
            residual = np.minimum(np.abs(z_delta - predicted_first), np.abs(z_delta - predicted_second))
        n_dot = np.sum(normals[first] * normals[second], axis=-1)
        depth_break = np.isfinite(residual) & (residual > depth_threshold)
        seam = valid_pair & (depth_break | (n_dot < normal_cosine_threshold))
        edges[first] |= seam
        edges[second] |= seam
        edges[first] |= valid[first] ^ valid[second]
        edges[second] |= valid[first] ^ valid[second]
    dilated = Image.fromarray(edges.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
    edges = (np.asarray(dilated) > 0) & valid
    line_art = np.full(valid.shape, 255, dtype=np.uint8)
    line_art[edges] = 18
    return Image.fromarray(normalized_depth, mode="L"), Image.fromarray(line_art, mode="L"), valid


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--id", help="Generate passes for one measured model")
    parser.add_argument("--force", action="store_true", help="Regenerate auxiliary passes even if all evidence is current")
    args = parser.parse_args()
    geometry_root = args.root / "pipeline" / "output" / "geometry"
    manifest_path = geometry_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    targets = [record for record in manifest["entries"] if not args.id or record["id"] == args.id]
    if args.id and not targets:
        raise ValueError(f"No geometry entry {args.id!r} in the manifest")
    render_records = {record["id"]: record for record in manifest.get("renders", [])}
    generated = 0
    for entry in targets:
        model_root = geometry_root / entry["id"]
        render_root = model_root / "render"
        record = render_records.get(entry["id"], {})
        if not args.force and render_record_is_current(record, entry, model_root):
            continue
        beauty = render_root / "beauty.png"
        mask = render_root / "mask.png"
        anchor_path = render_root / "anchors.json"
        if not all(path.is_file() for path in (beauty, mask, anchor_path)):
            raise FileNotFoundError(f"{entry['id']}: render beauty, mask, and camera anchors must exist first")
        anchors = json.loads(anchor_path.read_text(encoding="utf-8"))
        mesh_hash = verify_mesh_identity(entry, model_root)
        if (
            anchors.get("sourceStlSha256") != mesh_hash or record.get("sourceStlSha256") != mesh_hash
            or record.get("rendererSourceSha256") != renderer_source_sha256(record.get("rendererKind", "cpu"))
            or any(file_sha256(model_root / record[key]) != record.get("artifactSha256", {}).get(key) for key in ("image", "mask", "anchors") if record.get(key))
        ):
            raise ValueError(f"{entry['id']}: beauty render or camera identity is stale; run render.py first")
        mesh = trimesh.load(model_root / "final.stl", force="mesh", process=False)
        if not isinstance(mesh, trimesh.Trimesh) or mesh.is_empty:
            raise ValueError(f"{entry['id']}: STL did not load as a nonempty triangle mesh")
        depth_image, line_image, projected_mask = auxiliary_images(mesh, anchors)
        if record.get("rendererKind") == "blender":
            # This same-camera geometry query adds the visible feature anchor;
            # the accepted Blender beauty pixels remain unchanged.
            from render_cpu import beauty_image
            beauty_image(mesh, anchors, entry, line_image)
        section = section_view(mesh, entry, anchors.get("namedProjectedAnchors", {}).get("feature_focus"))
        if section is not None:
            anchors["sectionView"] = section
        write_json_if_changed(anchor_path, anchors)
        depth_path, line_path = render_root / "depth.png", render_root / "lineart.png"
        with Image.open(mask) as mask_image:
            blender_mask = np.asarray(mask_image.convert("RGBA"))[:, :, 3] > 0
        intersection = np.logical_and(projected_mask, blender_mask).sum()
        union = np.logical_or(projected_mask, blender_mask).sum()
        silhouette_iou = float(intersection / union) if union else 0.0
        depth_levels = int(np.unique(np.asarray(depth_image)).size)
        line_pixels = np.asarray(line_image)
        line_ink_ratio = float(np.count_nonzero(line_pixels < 100) / line_pixels.size)
        if silhouette_iou < 0.84:
            raise ValueError(f"{entry['id']}: CPU camera projection disagrees with Blender silhouette (IoU {silhouette_iou:.3f})")
        check_auxiliary_content(entry, depth_levels, line_ink_ratio)
        depth_image.save(depth_path, optimize=True)
        line_image.save(line_path, optimize=True)
        record.update({"lineart": "render/lineart.png", "depth": "render/depth.png"})
        record["auxiliaryPasses"] = "Deterministic CPU z-buffer from final.stl and Blender camera anchors"
        record["auxiliaryPassChecks"] = {
            "blenderMaskIoU": round(silhouette_iou, 5),
            "depthGrayscaleLevels": depth_levels,
            "lineInkRatio": round(line_ink_ratio, 5),
        }
        render_records[entry["id"]] = stamp_render_record(record, entry, model_root, record["rendererKind"])
        generated += 1
        print(f"{entry['id']}: {line_path.stat().st_size} B lineart, {depth_path.stat().st_size} B depth")

    manifest["renders"] = [render_records[key] for key in sorted(render_records)]
    if generated:
        settings = manifest.setdefault("renderSettings", {})
        settings["auxiliaryPasses"] = "Deterministic CPU z-buffer from final.stl and Blender camera anchors"
        settings["passes"] = ["beauty", "lineart", "depth", "mask"]
    write_json_if_changed(manifest_path, manifest)
    print(f"Generated auxiliary passes for {generated} models; reused {len(targets) - generated} unchanged passes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
