"""Deterministic, fixed-camera beauty renders for reviewed ShapeLex STL models.

Run inside Blender: blender --background --python-exit-code 1 --python this_file -- --root PROJECT_ROOT
STLs are imported in millimetres without geometry scaling. Rendering normalizes
camera framing only; it never changes the source mesh or its exported units.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_identity import render_record_is_current, stamp_render_record, verify_mesh_identity, write_json_if_changed

import numpy as np
from model_anchors import named_world_anchors
from material_roles import FLAT, PALETTE, face_roles
try:
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
except ImportError:
    bpy=None


def args_after_separator() -> dict[str, str]:
    args = sys.argv[sys.argv.index("--") + 1:]
    values = dict(zip(args[::2], args[1::2]))
    return values


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def set_material(obj, entry):
    obj.data.materials.clear()
    for index, (name, rgb) in enumerate(zip(('base stock', 'named feature', 'second part', 'flat profile'), PALETTE)):
        material = bpy.data.materials.new('ShapeLex | matte ' + name)
        linear = tuple(c / 255 / 12.92 if c <= 10 else ((c / 255 + .055) / 1.055)**2.4 for c in rgb) + (1,)
        material.diffuse_color = linear
        material.use_nodes = True
        bsdf = material.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = linear
        bsdf.inputs['Metallic'].default_value = 0
        bsdf.inputs['Roughness'].default_value = 1
        if index == FLAT:
            nodes = material.node_tree.nodes
            emission = nodes.new('ShaderNodeEmission')
            emission.inputs['Color'].default_value = linear
            emission.inputs['Strength'].default_value = 1
            material.node_tree.links.new(emission.outputs['Emission'], nodes.get('Material Output').inputs['Surface'])
        obj.data.materials.append(material)
    roles, _ = face_roles(entry, np.asarray([tuple(face.center) for face in obj.data.polygons]), entry['brepBoundsMm'])
    for face, role in zip(obj.data.polygons, roles):
        face.material_index = int(role)




def render_one(entry: dict, root: Path) -> dict:
    verify_mesh_identity(entry, root / entry["id"])
    clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001  # one Blender coordinate unit represents 1 mm
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.image_settings.compression = 20
    scene.render.filepath = str(root / entry["id"] / "render" / "beauty.png")
    scene.view_settings.view_transform = "Standard"
    flat_view = entry.get("category") in {"section", "shape-2d"}
    scene.view_settings.look = "None" if flat_view else "Medium High Contrast"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.render.resolution_percentage = 100
    scene.camera = None
    scene.world.color = (0.94, 0.96, 0.97)

    stl_path = root / entry["id"] / "final.stl"
    if not stl_path.is_file():
        raise FileNotFoundError(stl_path)
    bpy.ops.wm.stl_import(filepath=str(stl_path), global_scale=1.0, use_scene_unit=False)
    imported = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if len(imported) != 1:
        raise RuntimeError(f"{entry['id']}: expected one STL mesh object, imported {len(imported)}")
    obj = imported[0]
    obj.name = f"ShapeLex_{entry['id']}"
    obj.data.name = f"Mesh_{entry['id']}"
    set_material(obj, entry)
    bpy.context.view_layer.update()

    world_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    center = sum(world_corners, Vector()) / 8
    dimensions = obj.dimensions.copy()
    longest = max(dimensions)
    if longest <= 0:
        raise RuntimeError(f"{entry['id']}: zero-sized geometry")
    # One camera recipe for all models, with orthographic framing derived from
    # the measured artifact envelope. Geometry is never rescaled for display.
    direction = (0, 0, 1) if entry.get("category") in {"section", "shape-2d"} else (1, -1, 1)
    camera_direction = Vector(direction).normalized()
    camera_data = bpy.data.cameras.new("ShapeLex fixed orthographic camera")
    camera = bpy.data.objects.new("ShapeLex fixed orthographic camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = center + camera_direction * longest * 3.2
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = longest * 2.0
    camera_data.lens = 50
    # Default clipping would hide unusually large measured models such as the
    # geodesic dome even though their normalized projected bounds are on-screen.
    camera_data.clip_start = max(0.001, longest * 0.0001)
    camera_data.clip_end = max(1000.0, longest * 10.0)
    scene.camera = camera
    bpy.context.view_layer.update()
    camera_space = [camera.matrix_world.inverted() @ point for point in world_corners]
    span_x = max(point.x for point in camera_space) - min(point.x for point in camera_space)
    span_y = max(point.y for point in camera_space) - min(point.y for point in camera_space)
    aspect = scene.render.resolution_x / scene.render.resolution_y
    camera_data.ortho_scale = max(span_x, span_y * aspect) * 1.15
    if flat_view:
        camera_data.ortho_scale = max(camera_data.ortho_scale, 40 * aspect * 1.15)

    def add_area(name, offset, energy, size):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lamp.location = center + Vector(offset) * longest
        lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
    add_area("Key | soft upper left", (-3.0, -4.0, 5.0), 1800, longest * 1.3)
    add_area("Fill | soft front right", (4.0, -1.0, 2.5), 850, longest * 1.7)
    add_area("Rim | soft rear", (1.0, 4.0, 3.5), 1100, longest * 1.2)
    scene.render.image_settings.color_mode = "RGBA"
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    bg.inputs["Strength"].default_value = 1
    scene.render.film_transparent = False
    scene.eevee.taa_render_samples = 96
    if flat_view:
        scene.render.use_freestyle = True
        freestyle = scene.view_layers[0].freestyle_settings
        freestyle.crease_angle = math.radians(150)
        lineset = freestyle.linesets[0] if len(freestyle.linesets) else freestyle.linesets.new('ShapeLex flat outline')
        lineset.visibility = 'VISIBLE'
        lineset.select_silhouette = True
        lineset.select_border = True
        lineset.select_crease = True
        lineset.linestyle.color = tuple((c/255/12.92 if c <= 10 else ((c/255+.055)/1.055)**2.4) for c in (31,41,55))
        lineset.linestyle.thickness = 2.0

    output = root / entry["id"] / "render"
    output.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(output / "beauty.png")
    bpy.ops.render.render(write_still=True)
    # The silhouette pass must remain independent of the drawing strokes.
    scene.render.use_freestyle = False

    # Produce a same-camera, same-framing binary silhouette. The transparent
    # pixels remain empty, so SVG text bounds can be checked against real CAD
    # pixels without confusing the beauty render's lights or background.
    mask_material = bpy.data.materials.new("ShapeLex | silhouette mask")
    mask_material.use_nodes = True
    nodes = mask_material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1, 1, 1, 1)
    output_node = nodes.new("ShaderNodeOutputMaterial")
    mask_material.node_tree.links.new(emission.outputs["Emission"], output_node.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mask_material)
    bg.inputs["Color"].default_value = (0, 0, 0, 0)
    bg.inputs["Strength"].default_value = 0
    scene.render.film_transparent = True
    scene.render.filepath = str(output / "mask.png")
    bpy.ops.render.render(write_still=True)

    projected = {}
    for index, point in enumerate(world_corners):
        uv = world_to_camera_view(scene, camera, point)
        projected[f"bbox_corner_{index}"] = {"x": round(float(uv.x), 7), "y": round(float(1 - uv.y), 7), "depth": round(float(uv.z), 5)}
    named_projected = {}
    for name, coordinates in named_world_anchors(entry).items():
        uv = world_to_camera_view(scene, camera, Vector(coordinates))
        named_projected[name] = {
            "x": round(float(uv.x), 7), "y": round(float(1 - uv.y), 7),
            "depth": round(float(uv.z), 5), "worldMm": [round(float(v), 5) for v in coordinates],
        }
    bounds_projected = {}
    box_min = [min(float(point[i]) for point in world_corners) for i in range(3)]
    box_max = [max(float(point[i]) for point in world_corners) for i in range(3)]
    for axis, letter in enumerate("xyz"):
        if entry.get("category") in {"section", "shape-2d"} and letter == "z":
            continue
        start = list(box_min)
        end = list(box_min)
        # Place each envelope dimension on a visible top/front/right bounding
        # edge. This is only used when its span exactly matches a sample value.
        if letter == "x":
            start[2] = end[2] = box_max[2]
        elif letter == "y":
            start[0] = end[0] = box_max[0]
            start[2] = end[2] = box_max[2]
        else:
            start[0] = end[0] = box_max[0]
            start[1] = end[1] = box_min[1]
        end[axis] = box_max[axis]
        pair = []
        for suffix, coordinates in (("min", start), ("max", end)):
            uv = world_to_camera_view(scene, camera, Vector(coordinates))
            pair.append({
                "x": round(float(uv.x), 7), "y": round(float(1 - uv.y), 7),
                "depth": round(float(uv.z), 5),
                "worldMm": [round(float(v), 5) for v in coordinates],
            })
        bounds_projected[letter] = {"start": pair[0], "end": pair[1], "spanMm": round(box_max[axis] - box_min[axis], 6)}
    anchors = {
        "units": "mm",
        "camera": {"type": "ORTHO", "direction": list(direction), "orthoScaleMm": float(camera_data.ortho_scale), "resolution": [800, 600]},
        "meshBoundsMm": [[float(min(v[i] for v in world_corners)) for i in range(3)], [float(max(v[i] for v in world_corners)) for i in range(3)]],
        "meshDimensionsMm": [round(float(v), 6) for v in dimensions],
        "projectedBBoxCornersNormalized": projected,
        "namedProjectedAnchors": named_projected,
        "projectedBoundingDimensions": bounds_projected,
    }
    anchor_path = output / "anchors.json"
    anchors["sourceStlSha256"] = verify_mesh_identity(entry, root / entry["id"])
    anchor_path.write_text(json.dumps(anchors, indent=2) + "\n")
    record = {"id": entry["id"], "image": "render/beauty.png", "mask": "render/mask.png", "anchors": "render/anchors.json", "dimensionsMm": anchors["meshDimensionsMm"], "camera": anchors["camera"], "blenderVersion": bpy.app.version_string, "materialPaletteRgb": [list(color) for color in PALETTE]}
    return stamp_render_record(record, entry, root / entry["id"], "blender")


def main():
    args = args_after_separator()
    project = Path(args["--root"]).resolve()
    geometry_root = project / "pipeline" / "output" / "geometry"
    manifest_path = geometry_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    target_id = args.get("--id")
    targets = [entry for entry in manifest["entries"] if not target_id or entry["id"] == target_id]
    if target_id and not targets:
        raise ValueError(f"No geometry entry {target_id!r} in the manifest")
    previous = {record["id"]: record for record in manifest.get("renders", [])}
    if args.get("--pending-only"):
        targets = [entry for entry in targets if entry["id"] not in previous or not render_record_is_current(previous[entry["id"]], entry, geometry_root / entry["id"])]
    previous.update({record["id"]: record for record in (render_one(entry, geometry_root) for entry in targets)})
    rendered = [previous[key] for key in sorted(previous)]
    manifest["renders"] = rendered
    manifest["renderPendingCount"] = max(0, len(manifest["entries"]) - len(rendered))
    manifest["renderSettings"] = {"engine": "BLENDER_EEVEE", "resolution": [800, 600], "pngCompression": 20, "passes": ["beauty", "mask"], "materialPaletteRgb": [list(color) for color in PALETTE], "camera": "fixed orthographic isometric; no geometry scaling"}
    write_json_if_changed(manifest_path, manifest)
    print(f"ShapeLex rendered {len(rendered)} exact CAD meshes with Blender {bpy.app.version_string}.")


def native_job(path):
    """Native ray tracing of the exact STL with the CPU technical palette.

    Separate emission passes produce camera depth and world normals directly
    from native geometry hits. No mesh simplification or proxy is used.
    """
    job=json.loads(Path(path).read_text());record=job['record'];anchors=job['anchors'];output=Path(job['output'])
    (output/'runtime.json').write_text(json.dumps({'blender':bpy.app.version_string,'buildHash':bpy.app.build_hash.decode(errors='replace'),'python':sys.version,'numpy':np.__version__}))
    clear_scene();scene=bpy.context.scene
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=1
    scene.cycles.use_denoising=False;scene.cycles.seed=17;scene.cycles.max_bounces=1
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
    scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA'
    scene.view_settings.view_transform='Raw';scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
    scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.001
    if hasattr(bpy.ops.wm,'stl_import'):
        bpy.ops.wm.stl_import(filepath=job['stl'],global_scale=1.0,use_scene_unit=False)
    else:
        bpy.ops.import_mesh.stl(filepath=job['stl'],global_scale=1.0,use_scene_unit=False)
    obj=next(o for o in bpy.context.selected_objects if o.type=='MESH')
    lower,upper=np.asarray(record['boundsMm']);center=(lower+upper)/2;longest=max(upper-lower)
    toward=Vector(anchors['camera']['direction']).normalized()
    camera_data=bpy.data.cameras.new('ShapeLex native camera');camera=bpy.data.objects.new('ShapeLex native camera',camera_data)
    scene.collection.objects.link(camera);camera.location=Vector(center)+toward*(longest*3.2)
    camera.rotation_euler=(-toward).to_track_quat('-Z','Y').to_euler()
    camera_data.type='ORTHO';camera_data.ortho_scale=anchors['camera']['orthoScaleMm']
    camera_data.clip_start=max(.0001,longest*.00001);camera_data.clip_end=longest*20
    scene.camera=camera
    def material(name):
        mat=bpy.data.materials.new(name);mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear()
        emission=nodes.new('ShaderNodeEmission');out=nodes.new('ShaderNodeOutputMaterial')
        mat.node_tree.links.new(emission.outputs['Emission'],out.inputs['Surface'])
        return mat,nodes,mat.node_tree.links,emission
    obj.data.materials.clear()
    for i,rgb in enumerate(PALETTE):
        mat,nodes,links,emission=material('ShapeLex native role '+str(i))
        geometry=nodes.new('ShaderNodeNewGeometry')
        total=nodes.new('ShaderNodeValue');total.outputs[0].default_value=.28
        current=total.outputs[0]
        for direction,weight in (((-3,-4,5),.55),((4,-1,2.5),.28),((1,4,3.5),.20)):
            vector=Vector(direction).normalized();dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
            links.new(geometry.outputs['Normal'],dot.inputs[0]);dot.inputs[1].default_value=vector
            positive=nodes.new('ShaderNodeMath');positive.operation='MAXIMUM';positive.inputs[1].default_value=0
            links.new(dot.outputs['Value'],positive.inputs[0])
            weighted=nodes.new('ShaderNodeMath');weighted.operation='MULTIPLY';weighted.inputs[1].default_value=weight
            links.new(positive.outputs[0],weighted.inputs[0])
            addition=nodes.new('ShaderNodeMath');addition.operation='ADD';links.new(current,addition.inputs[0]);links.new(weighted.outputs[0],addition.inputs[1]);current=addition.outputs[0]
        clamp=nodes.new('ShaderNodeClamp');clamp.inputs['Min'].default_value=.55;clamp.inputs['Max'].default_value=1
        links.new(current,clamp.inputs['Value'])
        color=nodes.new('ShaderNodeVectorMath');color.operation='SCALE';color.inputs[0].default_value=tuple(v/255 for v in rgb)
        if i==FLAT:color.inputs[3].default_value=1
        else:links.new(clamp.outputs[0],color.inputs[3])
        links.new(color.outputs['Vector'],emission.inputs['Color']);obj.data.materials.append(mat)
    centers=np.empty(len(obj.data.polygons)*3,dtype=np.float32)
    obj.data.polygons.foreach_get('center',centers)
    roles,_=face_roles(record,centers.reshape(-1,3),record['brepBoundsMm'])
    obj.data.polygons.foreach_set('material_index',np.asarray(roles,dtype=np.int32))
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_depth='8'
    scene.render.filepath=str(output/'native-beauty.png');bpy.ops.render.render(write_still=True)
    # Native float EXRs avoid quantizing depth before deriving line art.
    normals=material('ShapeLex native normals');depth=material('ShapeLex native depth')
    mat,nodes,links,emission=normals;geometry=nodes.new('ShaderNodeNewGeometry')
    add=nodes.new('ShaderNodeVectorMath');add.operation='ADD';add.inputs[1].default_value=(1,1,1)
    links.new(geometry.outputs['Normal'],add.inputs[0]);scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs[3].default_value=.5
    links.new(add.outputs['Vector'],scale.inputs[0]);links.new(scale.outputs['Vector'],emission.inputs['Color'])
    mat,nodes,links,emission=depth;geometry=nodes.new('ShaderNodeNewGeometry')
    dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT';dot.inputs[1].default_value=toward
    links.new(geometry.outputs['Position'],dot.inputs[0]);mapping=nodes.new('ShaderNodeMapRange')
    mapping.inputs['From Min'].default_value=job['dotRange'][1];mapping.inputs['From Max'].default_value=job['dotRange'][0]
    mapping.inputs['To Min'].default_value=0;mapping.inputs['To Max'].default_value=1
    links.new(dot.outputs['Value'],mapping.inputs['Value']);links.new(mapping.outputs['Result'],emission.inputs['Color'])
    scene.render.image_settings.file_format='OPEN_EXR';scene.render.image_settings.color_depth='32'
    for name,item in (('depth',depth),('normals',normals)):
        obj.data.materials.clear();obj.data.materials.append(item[0])
        obj.data.polygons.foreach_set('material_index',np.zeros(len(obj.data.polygons),dtype=np.int32))
        scene.render.filepath=str(output/f'native-{name}.exr');bpy.ops.render.render(write_still=True)
        image=bpy.data.images.load(scene.render.filepath,check_existing=False);image.colorspace_settings.name='Non-Color'
        pixels=np.empty(1600*1200*4,dtype=np.float32);image.pixels.foreach_get(pixels)
        np.save(output/f'native-{name}.npy',pixels.reshape(1200,1600,4)[::-1])
        bpy.data.images.remove(image)


def native_anchors(record,model):
    """Bind native drawings, including sections, to the actual measured STL."""
    import trimesh
    from render_cpu import make_anchors
    from section_views import section_view
    mesh_hash=verify_mesh_identity(record,model)
    mesh=trimesh.load_mesh(model/'final.stl',force='mesh')
    if mesh.is_empty or not np.isfinite(mesh.vertices).all():
        raise ValueError(f"{record['id']}: native drawing requires a nonempty finite mesh")
    anchors=make_anchors(mesh,record['brepBoundsMm'],record)
    anchors['sourceStlSha256']=mesh_hash
    section=section_view(mesh,record,anchors['namedProjectedAnchors'].get('feature_focus'))
    if section is not None:anchors['sectionView']=section
    return anchors


def render_native(record,root):
    """System-Python coordinator for high-density STL native passes."""
    import subprocess,tempfile
    from PIL import Image,ImageFilter
    from render_cpu import make_anchors
    from render_passes import camera_basis,check_auxiliary_content
    from artifact_identity import renderer_source_sha256
    model=root/record['id'];mesh_hash=verify_mesh_identity(record,model);signature=renderer_source_sha256('blender')
    anchors=native_anchors(record,model)
    import gc
    gc.collect()
    lower,upper=np.asarray(record['boundsMm']);center=(lower+upper)/2;longest=float(max(upper-lower))
    toward=np.asarray(anchors['camera']['direction']);toward/=np.linalg.norm(toward)
    corners=np.asarray([(x,y,z) for x in (lower[0],upper[0]) for y in (lower[1],upper[1]) for z in (lower[2],upper[2])])
    dots=corners@toward;dot_range=[float(dots.min())-longest*.05,float(dots.max())+longest*.05]
    import os,shutil
    configured=os.environ.get('SHAPELEX_BLENDER')
    candidate=configured or shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender'
    executable=Path(candidate)
    if not executable.is_file():raise RuntimeError('Native Blender executable is unavailable; set SHAPELEX_BLENDER to its installed path')
    with tempfile.TemporaryDirectory(prefix='.native-',dir=model) as directory:
        temp=Path(directory);job={'record':record,'anchors':anchors,'output':str(temp),'stl':str(model/'final.stl'),'dotRange':dot_range}
        job_path=temp/'job.json';job_path.write_text(json.dumps(job))
        result=subprocess.run([str(executable),'--background','--factory-startup','--python-exit-code','1','--python',str(Path(__file__).resolve()),'--','--native-job',str(job_path)],capture_output=True,text=True,timeout=240)
        if result.returncode:raise RuntimeError(result.stdout[-2000:]+result.stderr[-2000:])
        raw=Image.open(temp/'native-beauty.png').convert('RGBA');beauty_alpha=np.asarray(raw)[...,3]>0
        depth_raw=np.load(temp/'native-depth.npy');normal_raw=np.load(temp/'native-normals.npy');covered=depth_raw[...,3]>.001
        union=np.logical_or(beauty_alpha,covered).sum()
        iou=float(np.logical_and(beauty_alpha,covered).sum()/union) if union else 0
        if iou<.995:raise ValueError(f'{record["id"]}: native beauty and depth silhouettes disagree ({iou:.6f})')
        width,height=800,600;scale=2
        high_depth=longest*3.2+float(center@toward)-(dot_range[1]-depth_raw[...,0]*(dot_range[1]-dot_range[0]))
        high_depth[~covered]=np.inf
        blocks=high_depth.reshape(height,scale,width,scale).transpose(0,2,1,3).reshape(height,width,4)
        sample=np.argmin(blocks,axis=-1);z=np.take_along_axis(blocks,sample[...,None],axis=-1)[...,0];valid=np.isfinite(z)
        n=(normal_raw[...,:3]*2-1).reshape(height,scale,width,scale,3).transpose(0,2,1,3,4).reshape(height,width,4,3)
        n=np.take_along_axis(n,sample[...,None,None],axis=-2)[...,0,:]
        n/=np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-8)
        right,up,toward=camera_basis(anchors['camera']['direction']);nx=n@right;ny=n@up;nz=n@toward
        rows,columns=np.indices(z.shape);sx=columns*2+sample%2;sy=rows*2+sample//2
        ortho=anchors['camera']['orthoScaleMm'];edges=np.zeros(z.shape,dtype=bool)
        for dy,dx in ((0,1),(1,0)):
            first=(slice(None,-dy or None),slice(None,-dx or None));second=(slice(dy or None,None),slice(dx or None,None))
            vx=(sx[second]-sx[first])*ortho/1599;vy=-(sy[second]-sy[first])*ortho*.75/1199
            with np.errstate(invalid='ignore',divide='ignore'):
                delta=z[second]-z[first]
                residual=np.minimum(abs(delta-(nx[first]*vx+ny[first]*vy)/nz[first]),abs(delta-(nx[second]*vx+ny[second]*vy)/nz[second]))
            seam=valid[first]&valid[second]&((residual>max(longest*.004,.04))|(np.sum(n[first]*n[second],axis=-1)<math.cos(math.radians(32))))
            boundary=valid[first]^valid[second];edges[first]|=seam|boundary;edges[second]|=seam|boundary
        ink=(np.asarray(Image.fromarray(edges.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(3)))>0)&valid
        line=np.full(z.shape,255,dtype=np.uint8);line[ink]=18
        depth_image=np.zeros(z.shape,dtype=np.uint8);near=float(z[valid].min());far=float(z[valid].max())
        depth_image[valid]=255 if far-near<1e-8 else np.clip((far-z[valid])/(far-near)*255,0,255).astype(np.uint8)
        levels=int(np.unique(depth_image).size);ratio=float(np.count_nonzero(line<100)/(800*600));check_auxiliary_content(record,levels,ratio)
        white=Image.new('RGBA',raw.size,'white');white.alpha_composite(raw);beauty=white.convert('RGB').resize((800,600),Image.Resampling.LANCZOS)
        rgba=np.full((600,800,4),255,dtype=np.uint8);rgba[...,3]=valid.astype(np.uint8)*255
        out=model/'render';out.mkdir(exist_ok=True)
        if signature!=renderer_source_sha256('blender'):raise ValueError('native renderer source changed during the job')
        beauty.save(out/'beauty.png');Image.fromarray(rgba).save(out/'mask.png')
        Image.fromarray(depth_image).save(out/'depth.png');Image.fromarray(line).save(out/'lineart.png')
        write_json_if_changed(out/'anchors.json',anchors)
        render={'id':record['id'],'image':'render/beauty.png','mask':'render/mask.png','anchors':'render/anchors.json','depth':'render/depth.png','lineart':'render/lineart.png',
            'dimensionsMm':anchors['meshDimensionsMm'],'camera':anchors['camera'],'renderer':'Blender native geometry passes; exact STL, technical emission palette',
            'runtime':json.loads((temp/'runtime.json').read_text()),'materialPaletteRgb':[list(c) for c in PALETTE],'auxiliaryPassChecks':{'beautyMaskIoU':iou,'depthGrayscaleLevels':levels,'lineInkRatio':ratio},
            'auxiliaryPasses':'Separate native float camera-depth and world-normal passes; no mesh simplification'}
        render=stamp_render_record(render,record,model,'blender');write_json_if_changed(out/'record.json',render)
        return render


if __name__ == "__main__":
    if '--native-job' in sys.argv:native_job(sys.argv[sys.argv.index('--native-job')+1])
    elif '--native-render-id' in sys.argv:
        identifier=sys.argv[sys.argv.index('--native-render-id')+1]
        root=Path(__file__).resolve().parents[2]/'pipeline/output/geometry'
        record=json.loads((root/identifier/'geometry.json').read_text());render_native(record,root)
    else:main()
