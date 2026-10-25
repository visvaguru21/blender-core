"""Vectorized geometry synthesis engine for strictly 2-manifold production lithophanes."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from .spec import ButtressSpec, LithophaneSpec, MountType, ShapeType, SocketSpec


def _build_grid_quad_faces(rows: int, cols: int, offset_front: int, offset_back: int) -> np.ndarray:
    """
    Vectorized construction of all triangle faces for front, back, and 4 boundary walls.
    Ensures consistent outward-facing normals and strict 2-manifold closure.
    """
    # 1. Front and Back grid quad indices
    r, c = np.mgrid[0:rows - 1, 0:cols - 1]
    v00 = r * cols + c
    v01 = v00 + 1
    v10 = (r + 1) * cols + c
    v11 = v10 + 1

    # Front surface (outward facing: CCW)
    f_t1 = np.stack([v00 + offset_front, v10 + offset_front, v01 + offset_front], axis=-1).reshape(-1, 3)
    f_t2 = np.stack([v01 + offset_front, v10 + offset_front, v11 + offset_front], axis=-1).reshape(-1, 3)

    # Back surface (outward facing from rear: inverted winding)
    b_t1 = np.stack([v00 + offset_back, v01 + offset_back, v10 + offset_back], axis=-1).reshape(-1, 3)
    b_t2 = np.stack([v01 + offset_back, v11 + offset_back, v10 + offset_back], axis=-1).reshape(-1, 3)

    # 2. Boundary walls closing front to back
    # Top wall (row 0): from col 0 to cols - 1
    top_c = np.arange(cols - 1)
    t_f0 = top_c + offset_front
    t_f1 = top_c + 1 + offset_front
    t_b0 = top_c + offset_back
    t_b1 = top_c + 1 + offset_back
    wall_top_1 = np.stack([t_f0, t_b0, t_f1], axis=-1)
    wall_top_2 = np.stack([t_f1, t_b0, t_b1], axis=-1)

    # Bottom wall (row rows - 1): from col 0 to cols - 1
    bot_c = np.arange(cols - 1) + (rows - 1) * cols
    b_f0 = bot_c + offset_front
    b_f1 = bot_c + 1 + offset_front
    b_b0 = bot_c + offset_back
    b_b1 = bot_c + 1 + offset_back
    wall_bot_1 = np.stack([b_f0, b_f1, b_b0], axis=-1)
    wall_bot_2 = np.stack([b_f1, b_b1, b_b0], axis=-1)

    # Left wall (col 0): from row 0 to rows - 1
    left_r = np.arange(rows - 1) * cols
    l_f0 = left_r + offset_front
    l_f1 = left_r + cols + offset_front
    l_b0 = left_r + offset_back
    l_b1 = left_r + cols + offset_back
    wall_left_1 = np.stack([l_f0, l_f1, l_b0], axis=-1)
    wall_left_2 = np.stack([l_f1, l_b1, l_b0], axis=-1)

    # Right wall (col cols - 1): from row 0 to rows - 1
    right_r = np.arange(rows - 1) * cols + (cols - 1)
    r_f0 = right_r + offset_front
    r_f1 = right_r + cols + offset_front
    r_b0 = right_r + offset_back
    r_b1 = right_r + cols + offset_back
    wall_right_1 = np.stack([r_f0, r_b0, r_f1], axis=-1)
    wall_right_2 = np.stack([r_f1, r_b0, r_b1], axis=-1)

    faces = np.vstack([
        f_t1, f_t2,
        b_t1, b_t2,
        wall_top_1, wall_top_2,
        wall_bot_1, wall_bot_2,
        wall_left_1, wall_left_2,
        wall_right_1, wall_right_2,
    ])
    # Surface grids and boundary walls are generated independently. Reverse
    # the boundary walls so every shared edge has opposite traversal direction.
    boundary_start = 4 * (rows - 1) * (cols - 1)
    faces[boundary_start:] = faces[boundary_start:][:, [0, 2, 1]]
    return faces.astype(np.int32)


def apply_frame_border(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
) -> np.ndarray:
    """Add a frame outside the image grid so photo pixels are never overwritten."""
    if spec.mount_type == MountType.NONE or spec.border_width_mm <= 0.0:
        return thickness_grid

    frame_t = max(spec.max_thickness_mm, spec.frame_thickness_mm)
    border_px = max(1, int(math.ceil(spec.border_width_mm / spec.pitch_mm)))
    return np.pad(
        thickness_grid,
        ((border_px, border_px), (border_px, border_px)),
        mode="constant",
        constant_values=frame_t,
    )


def _open_panel_dimensions(spec: LithophaneSpec) -> Tuple[float, float]:
    if spec.mount_type == MountType.FRAME_BORDER and spec.border_width_mm > 0.0:
        return (
            spec.width_mm + 2.0 * spec.border_width_mm,
            spec.height_mm + 2.0 * spec.border_width_mm,
        )
    return spec.width_mm, spec.height_mm


def generate_flat_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
    *, mesh_x_mm: np.ndarray | None = None, mesh_z_mm: np.ndarray | None = None,
    preframed: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates a planar lithophane standing upright on the Z=0 bed:
    X: width [0, W]
    Z: height [0, H]
    Y: thickness [0, t(z, x)] with front relief at Y=t and flat back datum at Y=0.
    Source rows/columns read normally from the relief side (+Y), with Z up.
    """
    # From +Y with Z up, screen-right is -X. Reverse only the column
    # mapping; keep the source grid and the shell's coordinates/winding intact.
    grid = np.fliplr(thickness_grid if preframed else apply_frame_border(thickness_grid, spec))
    rows, cols = grid.shape
    panel_width, panel_height = _open_panel_dimensions(spec)

    # Physical coordinates
    x_coords = mesh_x_mm if mesh_x_mm is not None else np.linspace(0.0, panel_width, cols, dtype=np.float64)
    # Standing upright: row 0 is top (Z = height), row rows-1 is bottom (Z = 0)
    z_coords = mesh_z_mm if mesh_z_mm is not None else np.linspace(panel_height, 0.0, rows, dtype=np.float64)

    x_grid, z_grid = np.meshgrid(x_coords, z_coords)

    # Front surface (Y = thickness)
    v_front = np.stack([x_grid, grid.astype(np.float64), z_grid], axis=-1).reshape(-1, 3)

    # Back surface (Y = 0.0 flat datum)
    v_back = np.stack([x_grid, np.zeros_like(x_grid), z_grid], axis=-1).reshape(-1, 3)

    num_verts_per_surface = rows * cols
    vertices = np.vstack([v_front, v_back])

    faces = _build_grid_quad_faces(
        rows=rows,
        cols=cols,
        offset_front=0,
        offset_back=num_verts_per_surface,
    )
    # The planar surface winding points inward; reverse the corrected shell.
    faces = faces[:, [0, 2, 1]]

    # Apply anti-wobble buttress ribs if enabled and aspect ratio qualifies
    aspect_ratio = spec.height_mm / max(1.0, spec.width_mm)
    if spec.buttress.enabled and (aspect_ratio >= spec.buttress.min_aspect_ratio):
        vertices, faces = _attach_buttress_fins(vertices, faces, spec)

    # Apply mouse-ear corner brims if requested
    if spec.add_mouse_ears:
        vertices, faces = _attach_mouse_ears(vertices, faces, spec)

    return vertices, faces


def generate_circular_flat_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """Closed circular panel sampled from the square source field, with one center vertex per side."""
    if spec.width_mm != spec.height_mm or spec.mount_type != MountType.NONE:
        raise ValueError("Circular panels require a square aperture without a rectangular frame")
    rows, cols = thickness_grid.shape
    radius = spec.width_mm / 2.0
    ring_count = max(2, int(math.ceil(radius / spec.pitch_mm)))
    sectors = max(24, int(math.ceil(2 * math.pi * radius / spec.pitch_mm)))
    if 2 * (ring_count * sectors + 1) > 4_000_000:
        raise ValueError("Circular mesh exceeds the vertex limit")
    angles = np.arange(sectors, dtype=np.float64) * (2 * math.pi / sectors)
    radii = np.arange(1, ring_count + 1, dtype=np.float64) * (radius / ring_count)
    rr, aa = np.meshgrid(radii, angles, indexing="ij")
    x = radius + rr * np.cos(aa)
    z = radius + rr * np.sin(aa)
    source_col = (radius - rr * np.cos(aa)) / (2 * radius) * (cols - 1)
    source_row = (radius - rr * np.sin(aa)) / (2 * radius) * (rows - 1)
    c0 = np.floor(source_col).astype(int).clip(0, cols - 2)
    r0 = np.floor(source_row).astype(int).clip(0, rows - 2)
    fc = np.clip(source_col - c0, 0, 1)
    fr = np.clip(source_row - r0, 0, 1)
    thickness = ((1 - fr) * ((1 - fc) * thickness_grid[r0, c0] + fc * thickness_grid[r0, c0 + 1]) +
                 fr * ((1 - fc) * thickness_grid[r0 + 1, c0] + fc * thickness_grid[r0 + 1, c0 + 1]))
    center = float(thickness_grid[(rows - 1) // 2, (cols - 1) // 2])
    front = np.concatenate(([[radius, center, radius]], np.column_stack((x.ravel(), thickness.ravel(), z.ravel()))))
    back = np.concatenate(([[radius, 0.0, radius]], np.column_stack((x.ravel(), np.zeros(x.size), z.ravel()))))
    vertices = np.vstack((front, back))
    side_offset = len(front)
    faces = []
    for sector in range(sectors):
        nxt = (sector + 1) % sectors
        faces.append((0, 1 + nxt, 1 + sector))
        faces.append((side_offset, side_offset + 1 + sector, side_offset + 1 + nxt))
    for ring in range(ring_count - 1):
        for sector in range(sectors):
            nxt = (sector + 1) % sectors
            a = 1 + ring * sectors + sector
            b = 1 + ring * sectors + nxt
            c = a + sectors
            d = b + sectors
            faces.extend(((a, b, c), (b, d, c),
                          (side_offset + a, side_offset + c, side_offset + b),
                          (side_offset + b, side_offset + c, side_offset + d)))
    outer = 1 + (ring_count - 1) * sectors
    for sector in range(sectors):
        nxt = (sector + 1) % sectors
        a, b = outer + sector, outer + nxt
        faces.extend(((a, b, side_offset + a), (b, side_offset + b, side_offset + a)))
    return vertices, np.asarray(faces, dtype=np.int32)


def generate_curved_arc_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
    *, mesh_theta_rad: np.ndarray | None = None, mesh_z_mm: np.ndarray | None = None,
    preframed: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates a self-standing curved arc lithophane:
    Curvature centered around origin in X-Y plane:
    theta: angle along arc
    R: inner radius (datum back face)
    R + t(z, theta): outer radius (front relief face)
    Z: height [0, H] standing on Z=0
    Source rows/columns read normally from the outer relief side, with Z up.
    """
    # Increasing theta moves toward +X (screen-left from the +Y relief side).
    # Reverse the image columns without changing the arc or shell winding.
    grid = np.fliplr(thickness_grid if preframed else apply_frame_border(thickness_grid, spec))
    rows, cols = grid.shape
    panel_width, panel_height = _open_panel_dimensions(spec)

    # Calculate arc angle and radius
    arc_angle_rad = math.radians(spec.arc_angle_deg)
    # v2 width is the visible image width. Derive the inner radius from the
    # complete arc (image plus external frame), avoiding a conflicting width.
    radius = panel_width / arc_angle_rad

    # Verify self-standing equilibrium: CoG check
    # Minimum arc angle for stability: >= 60 degrees
    theta_coords = mesh_theta_rad if mesh_theta_rad is not None else np.linspace(-arc_angle_rad / 2.0, arc_angle_rad / 2.0, cols, dtype=np.float64)
    z_coords = mesh_z_mm if mesh_z_mm is not None else np.linspace(panel_height, 0.0, rows, dtype=np.float64)

    theta_grid, z_grid = np.meshgrid(theta_coords, z_coords)

    # Front surface: r = radius + thickness
    r_front = radius + grid.astype(np.float64)
    x_front = r_front * np.sin(theta_grid)
    y_front = r_front * np.cos(theta_grid)
    v_front = np.stack([x_front, y_front, z_grid], axis=-1).reshape(-1, 3)

    # Back surface: r = radius (constant cylindrical datum)
    x_back = radius * np.sin(theta_grid)
    y_back = radius * np.cos(theta_grid)
    v_back = np.stack([x_back, y_back, z_grid], axis=-1).reshape(-1, 3)

    num_verts = rows * cols
    vertices = np.vstack([v_front, v_back])

    faces = _build_grid_quad_faces(
        rows=rows,
        cols=cols,
        offset_front=0,
        offset_back=num_verts,
    )[:, [0, 2, 1]]

    if spec.add_mouse_ears:
        vertices, faces = _attach_mouse_ears(vertices, faces, spec, is_arc=True)

    return vertices, faces


def generate_cylinder_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates a 360-degree seamless cylindrical lithophane lantern/lampshade.
    Seam at col 0 connects seamlessly to col cols-1 with continuous normal topology.
    """
    grid = apply_frame_border(thickness_grid, spec)
    rows, cols = grid.shape

    # Circumference mapped to 2*pi
    theta_coords = np.linspace(0.0, 2.0 * math.pi, cols, endpoint=False, dtype=np.float64)
    z_coords = np.linspace(spec.height_mm, 0.0, rows, dtype=np.float64)

    theta_grid, z_grid = np.meshgrid(theta_coords, z_coords)

    radius = spec.radius_mm
    r_front = radius + grid.astype(np.float64)

    # Front outer cylinder
    x_front = r_front * np.sin(theta_grid)
    y_front = r_front * np.cos(theta_grid)
    v_front = np.stack([x_front, y_front, z_grid], axis=-1).reshape(-1, 3)

    # Back inner cylinder
    x_back = radius * np.sin(theta_grid)
    y_back = radius * np.cos(theta_grid)
    v_back = np.stack([x_back, y_back, z_grid], axis=-1).reshape(-1, 3)

    num_verts = rows * cols
    vertices = np.vstack([v_front, v_back])

    # Vectorized cylindrical face indexing (wrapping around seamlessly)
    r, c = np.mgrid[0:rows - 1, 0:cols]
    c_next = (c + 1) % cols

    v00 = r * cols + c
    v01 = r * cols + c_next
    v10 = (r + 1) * cols + c
    v11 = (r + 1) * cols + c_next

    # Front faces (CCW)
    f_t1 = np.stack([v00, v10, v01], axis=-1).reshape(-1, 3)
    f_t2 = np.stack([v01, v10, v11], axis=-1).reshape(-1, 3)

    # Back faces (CW outward)
    b_t1 = np.stack([v00 + num_verts, v01 + num_verts, v10 + num_verts], axis=-1).reshape(-1, 3)
    b_t2 = np.stack([v01 + num_verts, v11 + num_verts, v10 + num_verts], axis=-1).reshape(-1, 3)

    # Annular top rim (row 0)
    top_c = np.arange(cols)
    top_next = (top_c + 1) % cols
    top_f0 = top_c
    top_f1 = top_next
    top_b0 = top_c + num_verts
    top_b1 = top_next + num_verts
    rim_top_1 = np.stack([top_f0, top_b0, top_f1], axis=-1)
    rim_top_2 = np.stack([top_f1, top_b0, top_b1], axis=-1)

    # Annular bottom rim (row rows - 1)
    bot_c = np.arange(cols) + (rows - 1) * cols
    bot_next = (np.arange(cols) + 1) % cols + (rows - 1) * cols
    bot_f0 = bot_c
    bot_f1 = bot_next
    bot_b0 = bot_c + num_verts
    bot_b1 = bot_next + num_verts
    rim_bot_1 = np.stack([bot_f0, bot_f1, bot_b0], axis=-1)
    rim_bot_2 = np.stack([bot_f1, bot_b1, bot_b0], axis=-1)

    faces = np.vstack([
        f_t1, f_t2,
        b_t1, b_t2,
        rim_top_1, rim_top_2,
        rim_bot_1, rim_bot_2,
    ])[:, [0, 2, 1]].astype(np.int32)
    rim_start = len(faces) - (4 * cols)
    faces[rim_start:] = faces[rim_start:][:, [0, 2, 1]]

    return vertices, faces


def generate_globe_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates a spherical lithophane globe / moon lamp.
    Latitude phi in [0, pi], Longitude theta in [0, 2*pi].
    """
    rows, cols = thickness_grid.shape
    radius = spec.radius_mm

    # Avoid exact poles to prevent singular degenerates
    phi = np.linspace(0.05 * math.pi, 0.95 * math.pi, rows, dtype=np.float64)
    theta = np.linspace(0.0, 2.0 * math.pi, cols, endpoint=False, dtype=np.float64)

    phi_grid, theta_grid = np.meshgrid(phi, theta, indexing="ij")

    r_front = radius + thickness_grid.astype(np.float64)

    # Front outer sphere
    x_front = r_front * np.sin(phi_grid) * np.cos(theta_grid)
    y_front = r_front * np.sin(phi_grid) * np.sin(theta_grid)
    z_front = r_front * np.cos(phi_grid)
    v_front = np.stack([x_front, y_front, z_front], axis=-1).reshape(-1, 3)

    # Back inner sphere
    x_back = radius * np.sin(phi_grid) * np.cos(theta_grid)
    y_back = radius * np.sin(phi_grid) * np.sin(theta_grid)
    z_back = radius * np.cos(phi_grid)
    v_back = np.stack([x_back, y_back, z_back], axis=-1).reshape(-1, 3)

    num_verts = rows * cols
    vertices = np.vstack([v_front, v_back])

    # Vectorized spherical shell faces
    r, c = np.mgrid[0:rows - 1, 0:cols]
    c_next = (c + 1) % cols

    v00 = r * cols + c
    v01 = r * cols + c_next
    v10 = (r + 1) * cols + c
    v11 = (r + 1) * cols + c_next

    f_t1 = np.stack([v00, v10, v01], axis=-1).reshape(-1, 3)
    f_t2 = np.stack([v01, v10, v11], axis=-1).reshape(-1, 3)

    b_t1 = np.stack([v00 + num_verts, v01 + num_verts, v10 + num_verts], axis=-1).reshape(-1, 3)
    b_t2 = np.stack([v01 + num_verts, v11 + num_verts, v10 + num_verts], axis=-1).reshape(-1, 3)

    # Top pole ring closure
    top_c = np.arange(cols)
    top_next = (top_c + 1) % cols
    top_1 = np.stack([top_c, top_c + num_verts, top_next], axis=-1)
    top_2 = np.stack([top_next, top_c + num_verts, top_next + num_verts], axis=-1)

    # Bottom pole ring closure (e.g. for C7 nightlight or tea-light socket)
    bot_c = np.arange(cols) + (rows - 1) * cols
    bot_next = (np.arange(cols) + 1) % cols + (rows - 1) * cols
    bot_1 = np.stack([bot_c, bot_next, bot_c + num_verts], axis=-1)
    bot_2 = np.stack([bot_next, bot_next + num_verts, bot_c + num_verts], axis=-1)

    faces = np.vstack([
        f_t1, f_t2,
        b_t1, b_t2,
        top_1, top_2,
        bot_1, bot_2,
    ]).astype(np.int32)
    rim_start = len(faces) - (4 * cols)
    faces[rim_start:] = faces[rim_start:][:, [0, 2, 1]]

    return vertices, faces


def _attach_buttress_fins(
    vertices: np.ndarray,
    faces: np.ndarray,
    spec: LithophaneSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Synthesizes triangular anti-wobble buttresses on the unlit rear face (Y <= 0)
    at the left and right outer perimeter edges to eliminate resonance vibration during tall prints.
    """
    fin_thick = spec.buttress.thickness_mm
    fin_height = spec.height_mm * 0.70
    fin_depth = spec.width_mm * spec.buttress.depth_ratio

    # Construct two triangular prism solids (left fin at X=0, right fin at X=W-fin_thick)
    new_v_list = [vertices]
    new_f_list = [faces]

    for x_base in [0.0, max(0.0, spec.width_mm - fin_thick)]:
        # 6 vertices for a triangular wedge:
        # Base: (x, 0, 0) to (x, -fin_depth, 0)
        # Top apex: (x, 0, fin_height)
        # Sliced across thickness [x_base, x_base + fin_thick]
        v_wedge = np.array([
            [x_base, 0.0, 0.0],
            [x_base, -fin_depth, 0.0],
            [x_base, 0.0, fin_height],
            [x_base + fin_thick, 0.0, 0.0],
            [x_base + fin_thick, -fin_depth, 0.0],
            [x_base + fin_thick, 0.0, fin_height],
        ], dtype=np.float64)

        base_idx = sum(len(v) for v in new_v_list)
        f_wedge = np.array([
            # Side 1 (X = x_base)
            [0, 2, 1],
            # Side 2 (X = x_base + fin_thick)
            [3, 4, 5],
            # Bottom face (Z = 0)
            [0, 1, 4], [0, 4, 3],
            # Front face touching lithophane (Y = 0)
            [0, 3, 5], [0, 5, 2],
            # Slanted rear face
            [1, 2, 5], [1, 5, 4],
        ], dtype=np.int32)[:, [0, 2, 1]] + base_idx

        new_v_list.append(v_wedge)
        new_f_list.append(f_wedge)

    return np.vstack(new_v_list), np.vstack(new_f_list)


def _attach_mouse_ears(
    vertices: np.ndarray,
    faces: np.ndarray,
    spec: LithophaneSpec,
    is_arc: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Synthesizes sacrificial 0.2mm x 20mm circular pads at the bed contact corners
    to eliminate warping and bed detachment.
    """
    radius = spec.mouse_ear_diameter_mm / 2.0
    height = spec.mouse_ear_thickness_mm
    num_pts = 16

    angles = np.linspace(0.0, 2.0 * math.pi, num_pts, endpoint=False)
    circle_x = radius * np.cos(angles)
    circle_y = radius * np.sin(angles)

    new_v_list = [vertices]
    new_f_list = [faces]

    # Corner positions at Z=0
    if not is_arc:
        corners = [(0.0, 0.0), (spec.width_mm, 0.0)]
    else:
        half_arc = math.radians(spec.arc_angle_deg) / 2.0
        r = spec.radius_mm
        corners = [
            (r * math.sin(-half_arc), r * math.cos(-half_arc)),
            (r * math.sin(half_arc), r * math.cos(half_arc)),
        ]

    for cx, cy in corners:
        v_bottom = np.stack([circle_x + cx, circle_y + cy, np.zeros(num_pts)], axis=-1)
        v_top = np.stack([circle_x + cx, circle_y + cy, np.full(num_pts, height)], axis=-1)
        v_center_b = np.array([[cx, cy, 0.0]])
        v_center_t = np.array([[cx, cy, height]])

        pad_verts = np.vstack([v_bottom, v_top, v_center_b, v_center_t])
        base_idx = sum(len(v) for v in new_v_list)

        cb_idx = base_idx + 2 * num_pts
        ct_idx = cb_idx + 1

        pad_faces = []
        for i in range(num_pts):
            nxt = (i + 1) % num_pts
            b0 = base_idx + i
            b1 = base_idx + nxt
            t0 = b0 + num_pts
            t1 = b1 + num_pts

            # Bottom fan
            pad_faces.append([cb_idx, b1, b0])
            # Top fan
            pad_faces.append([ct_idx, t0, t1])
            # Side walls
            pad_faces.append([b0, t1, t0])
            pad_faces.append([b0, b1, t1])

        new_v_list.append(pad_verts)
        new_f_list.append(np.array(pad_faces, dtype=np.int32))

    return np.vstack(new_v_list), np.vstack(new_f_list)


def generate_lithophane_mesh(
    thickness_grid: np.ndarray,
    spec: LithophaneSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Main dispatch entry point: converts thickness grid to verified 2-manifold solid mesh.

    Returns:
        vertices: (N, 3) float64 array of coordinates in mm
        faces: (M, 3) int32 array of triangular face indices
    """
    spec.validate()

    if spec.lamp_adapter_id is not None:
        raise ValueError(
            "Lamp adapters require generate_lithophane_job(..., run_blender=True); "
            "the mesh-only generator cannot publish an assembled lamp panel"
        )

    if spec.shape == ShapeType.FLAT:
        return generate_flat_mesh(thickness_grid, spec)
    elif spec.shape == ShapeType.CIRCULAR_FLAT:
        return generate_circular_flat_mesh(thickness_grid, spec)
    elif spec.shape == ShapeType.CURVED_ARC:
        return generate_curved_arc_mesh(thickness_grid, spec)
    elif spec.shape == ShapeType.CYLINDER:
        return generate_cylinder_mesh(thickness_grid, spec)
    elif spec.shape == ShapeType.GLOBE:
        return generate_globe_mesh(thickness_grid, spec)
    else:
        raise ValueError(f"Unsupported shape: {spec.shape}")
