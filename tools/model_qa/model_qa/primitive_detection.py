import numpy as np
import trimesh


def detect_primitives(mesh_input):
    """Analyzes 3D mesh geometry to detect bounding box dimensions, cylindrical features, and planar faces.

    :param mesh_input: File path (str) or loaded trimesh.Trimesh object
    :return: dict containing detected geometric primitives and recommended build123d parameter bindings
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    extents = [float(round(x, 2)) for x in mesh.extents]
    center = [float(round(x, 2)) for x in mesh.centroid]

    # Calculate distance to Z axis for vertices
    xy_dist = np.sqrt((mesh.vertices[:, 0] - center[0])**2 + (mesh.vertices[:, 1] - center[1])**2)
    min_r = float(round(np.min(xy_dist), 2))
    max_r = float(round(np.max(xy_dist), 2))

    # Face Normal Classification (Box vs Cylinder)
    # Box faces align predominantly with principal axes (X, Y, Z)
    normals = np.abs(mesh.face_normals)
    max_components = np.max(normals, axis=1)
    axis_aligned_ratio = float((max_components > 0.98).sum()) / float(len(normals)) if len(normals) > 0 else 1.0

    # If > 90% of face normals are aligned to X/Y/Z axes, it's a BOX
    is_box = axis_aligned_ratio > 0.85
    is_cylindrical = not is_box and len(normals) > 12

    primitives = {
        "bounding_box": {
            "width": extents[0],
            "length": extents[1],
            "height": extents[2],
            "center": center
        },
        "shape_type": "CYLINDER" if is_cylindrical else "BOX"
    }

    if is_cylindrical:
        primitives["cylinder"] = {
            "outer_radius": max_r,
            "outer_diameter": round(max_r * 2.0, 2),
            "inner_radius": min_r if min_r > 1.0 else 0.0,
            "inner_diameter": round(min_r * 2.0, 2) if min_r > 1.0 else 0.0,
            "height": extents[2]
        }
    else:
        primitives["box"] = {
            "width": extents[0],
            "length": extents[1],
            "height": extents[2],
            "wall_thickness": round((extents[0] - (min_r * 2.0)) / 2.0, 2) if min_r > 1.0 else 0.0
        }

    return primitives


def generate_build123d_code(primitives, part_name="RebuiltPart"):
    """Generates clean, parameterized build123d Python script code from detected primitives.

    :param primitives: Primitive detection dictionary
    :param part_name: Part class/variable name
    :return: Python code string
    """
    shape_type = primitives.get("shape_type", "BOX")
    bbox = primitives.get("bounding_box", {})

    code_lines = [
        "#!/usr/bin/env python3",
        '"""Auto-generated build123d CAD script produced by model_qa detect_primitives."""',
        "",
        "import argparse",
        "import os",
        "import sys",
        "from build123d import BuildPart, Box, Cylinder, Mode, Unit, export_step, export_stl, Mesher, ExportSVG",
        "",
        "def build_model(output_dir):",
        "    # Parameterized Dimension Bindings",
    ]

    if shape_type == "CYLINDER":
        cyl = primitives.get("cylinder", {})
        code_lines.extend([
            f"    outer_diameter = {cyl.get('outer_diameter', bbox.get('width', 50.0))}",
            f"    height = {cyl.get('height', bbox.get('height', 20.0))}",
            f"    inner_diameter = {cyl.get('inner_diameter', 0.0)}",
            "",
            "    with BuildPart() as part:",
            "        Cylinder(radius=outer_diameter / 2.0, height=height)",
            "        if inner_diameter > 0:",
            "            Cylinder(radius=inner_diameter / 2.0, height=height, mode=Mode.SUBTRACT)",
        ])
    else:
        box = primitives.get("box", {})
        code_lines.extend([
            f"    width = {box.get('width', 50.0)}",
            f"    length = {box.get('length', 50.0)}",
            f"    height = {box.get('height', 20.0)}",
            f"    wall_thickness = {box.get('wall_thickness', 0.0)}",
            "",
            "    with BuildPart() as part:",
            "        Box(width, length, height)",
            "        if wall_thickness > 0 and width > 2 * wall_thickness and length > 2 * wall_thickness:",
            "            Box(width - 2 * wall_thickness, length - 2 * wall_thickness, height, mode=Mode.SUBTRACT)",
        ])

    code_lines.extend([
        "",
        "    os.makedirs(output_dir, exist_ok=True)",
        '    export_step(part.part, os.path.join(output_dir, "model.step"), unit=Unit.MM)',
        '    export_stl(part.part, os.path.join(output_dir, "model.stl"))',
        "    try:",
        "        mesher = Mesher()",
        "        mesher.add_shape(part.part)",
        '        mesher.write(os.path.join(output_dir, "model.3mf"))',
        "    except Exception as e:",
        '        print(f"3MF Export warning: {e}")',
        "    try:",
        "        exporter = ExportSVG(scale=1.0)",
        "        exporter.add_shape(part.part)",
        '        exporter.write(os.path.join(output_dir, "drawing.svg"))',
        "    except Exception as e:",
        '        print(f"SVG Export warning: {e}")',
        "",
        "    return os.path.join(output_dir, 'model.step')",
        "",
        'if __name__ == "__main__":',
        "    parser = argparse.ArgumentParser()",
        '    parser.add_argument("--outdir", default="artifacts/rebuilt_output")',
        "    args = parser.parse_args()",
        "    build_model(args.outdir)",
    ])

    return "\n".join(code_lines)
