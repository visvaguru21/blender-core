"""Prepare inspectable candidates, then export only the exact approved review."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess

from .analysis import checked_mesh, cut_proposals, digest, file_hash, orientation_candidates
from .spec import normalize, identifier, keys
from .threemf import read_solids, write_assembly


def _write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False))


def prepare(raw, output_dir, *, base_dir=Path.cwd(), blender_executable="/Applications/Blender.app/Contents/MacOS/Blender"):
    """Build a review in a NEW directory; never change a live Blender project."""
    import trimesh

    # Validate existing source paths before creating a task directory.
    sources = raw.get("sources") if isinstance(raw, dict) else None
    if not isinstance(sources, list) or not 1 <= len(sources) <= 32:
        raise ValueError("Provide 1–32 named sources")
    original_inputs = []
    original_ids = set()
    for source in sources:
        keys(source, {"id", "path", "scale_to_mm", "color"}, {"id", "path"})
        identifier(source["id"])
        if source["id"] in original_ids:
            raise ValueError("Duplicate source ID")
        original_ids.add(source["id"])
        path = (Path(base_dir) / source["path"]).resolve()
        if not path.is_file() or path.suffix.lower() not in {".stl", ".3mf"}:
            raise ValueError("Expected an existing STL or 3MF source")
        original_inputs.append(dict(path=str(path), sha256=file_hash(path)))
    executable = Path(blender_executable).resolve()
    if not executable.is_file():
        raise ValueError("Blender executable unavailable")
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = out / "inputs"
    geometry = out / "geometry"
    printing = out / "print"
    inputs.mkdir()
    geometry.mkdir()
    printing.mkdir()
    request = deepcopy(raw)
    expanded = []
    for source, original in zip(sources, original_inputs):
        path = Path(original["path"])
        if path.suffix.lower() == ".3mf":
            if source.get("scale_to_mm", 1) != 1:
                raise ValueError("3MF units are read from the model, not overridden")
            for index, solid in enumerate(read_solids(path), 1):
                name = source["id"] + f"_{index:03}"
                normalized_path = inputs / (name + ".stl")
                solid["mesh"].export(normalized_path)
                expanded.append(dict(id=name, path=str(normalized_path), scale_to_mm=1,
                                     color=solid["color"] or source.get("color", "#B0BEC5")))
        else:
            copy = deepcopy(source)
            copy["path"] = str(path)
            expanded.append(copy)
    request["sources"] = expanded
    spec = normalize(request, base_dir)
    normalized_sources = []
    proposals = []
    baseline_paths = []
    for source in spec["sources"]:
        mesh = checked_mesh(source["path"])
        mesh.apply_scale(source["scale_to_mm"])
        staged = inputs / (source["id"] + "_normalized.stl")
        mesh.export(staged)
        normalized_sources.append(dict(id=source["id"], path=str(staged), color=source["color"]))
        proposals.append(dict(source=source["id"], cut_candidates=cut_proposals(mesh),
                              orientation_candidates=orientation_candidates(mesh, spec["printer"]["build_volume_mm"])))
        # The six real whole-model alternatives can later be sliced under the same profiles.
        if len(spec["sources"]) == 1:
            baseline_dir = out / "baseline"
            baseline_dir.mkdir()
            for index, orientation in enumerate(proposals[-1]["orientation_candidates"]):
                if orientation["envelope_fits"]:
                    baseline = mesh.copy()
                    baseline.apply_transform(orientation["transform"])
                    path = baseline_dir / f"whole_{index}.stl"
                    baseline.export(path)
                    baseline_paths.append(str(path))
    job_path = out / "worker_job.json"
    _write(job_path, dict(spec=spec, output_dir=str(geometry), normalized_sources=normalized_sources))
    command = [str(executable), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(Path(__file__).with_name("blender_worker.py")), "--", str(job_path)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=240, check=False)
    except subprocess.TimeoutExpired as exc:
        (out / "blender.log").write_text(str(exc))
        raise RuntimeError("Preview worker timed out; no approved export exists") from exc
    (out / "blender.log").write_text(result.stdout + result.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"Preview geometry failed; inspect {out / 'blender.log'}")
    worker = json.loads((geometry / "worker_report.json").read_text())
    parts = []
    for part in worker["parts"]:
        mesh = checked_mesh(part["path"])
        if abs(mesh.volume - part["volume_mm3"]) > max(.001, mesh.volume * 1e-4):
            raise ValueError("Independent STL volume round trip failed")
        orientations = orientation_candidates(mesh, spec["printer"]["build_volume_mm"])
        choice = orientations[0]
        oriented = mesh.copy()
        oriented.apply_transform(choice["transform"])
        print_path = printing / (part["id"] + ".stl")
        oriented.export(print_path)
        reloaded = checked_mesh(print_path)
        if abs(reloaded.volume - mesh.volume) > max(.001, mesh.volume * 1e-4):
            raise ValueError("Print orientation changed part volume")
        parts.append(dict(**part, assembly_sha256=file_hash(part["path"]),
                          print_path=str(print_path), print_sha256=file_hash(print_path),
                          orientation=choice, topology_gate="PASS", volume_round_trip_gate="PASS"))
    connected = {parts[0]["id"]}
    for _ in parts:
        for joint in worker["joints"]:
            pair = {joint["negative"], joint["positive"]}
            pair |= {feature["dowel_part"] for feature in joint["features"] if feature.get("dowel_part")}
            if connected & pair:
                connected |= pair
    review = dict(schema="blender-core.print-assembly.v1", status="AWAITING_REVIEW", spec=spec,
                  original_inputs=original_inputs,
                  normalized_sources=[dict(**s, sha256=file_hash(s["path"])) for s in normalized_sources],
                  implementation_sha256={p.name: file_hash(p) for p in Path(__file__).parent.glob("*.py")},
                  parts=parts, joints=worker["joints"],
                  proposals=proposals, baseline_paths=baseline_paths,
                  preview_path=str(geometry / "preview.png"), socket_preview_path=str(geometry / "sockets.png"), blend_path=str(geometry / "assembly.blend"),
                  command=command, blender_version=worker["blender_version"],
                  slicer_comparison=dict(status="BLOCKED", reason="No resolved profiles supplied; no savings claimed"),
                  fit_gate="BLOCKED" if worker["joints"] else "NOT_APPLICABLE",
                  envelope_gate="PASS" if all(p["orientation"]["envelope_fits"] for p in parts) else "FAIL",
                  collision_gate=worker["collision_gate"],
                  assembly_connectivity_gate="PASS" if len(connected) == len(parts) else "BLOCKED",
                  plate_layout_gate="BLOCKED", physical_print_gate="BLOCKED",
                  limitations=["Nominal envelope excludes brim/support/purge footprints; plate fit needs slicing",
                               "Removable pins have no verified retention or physical fit until calibrated",
                               "Only bounded planar cuts and explicit inter-solid interfaces are generated",
                               "Automatic cut proposals need geometry evaluation and slice comparison before recommendation"])
    _seal(review, out)
    return review


def _seal(review, out):
    review.pop("approval_id", None)
    artifacts = {}
    for part in review["parts"]:
        for key in ("path", "print_path"):
            artifacts[part[key]] = file_hash(part[key])
    for key in ("preview_path", "socket_preview_path", "blend_path"):
        artifacts[review[key]] = file_hash(review[key])
    for path in review["baseline_paths"]:
        artifacts[path] = file_hash(path)
    for source in review["normalized_sources"]:
        artifacts[source["path"]] = file_hash(source["path"])
    for group in review.get("slice_records", {}).values():
        for record in group:
            if record.get("sliced_3mf"):
                artifacts[record["sliced_3mf"]] = file_hash(record["sliced_3mf"])
            for path in list(record.get("profile_paths", {}).values()) + [record["evidence_path"]]:
                artifacts[path] = file_hash(path)
    review["artifacts"] = artifacts
    review["approval_id"] = digest(review)
    _write(Path(out) / "review.json", review)


def evaluate_slices(review_path, profiles, executable="/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"):
    from .slicing import slice_stl, slice_parts, compare, validate_profiles

    path = Path(review_path).resolve()
    review = _verified_review(path)
    validate_profiles(profiles, review["spec"])
    # A color-aware AMS baseline cannot be reconstructed by flattening into STL.
    if len(review["spec"]["sources"]) != 1 or any(c.get("negative_color") or c.get("positive_color") for c in review["spec"]["cuts"]):
        raise ValueError("Color workflows require a color-aware whole-model baseline; STL comparison would omit AMS purge")
    out = path.parent / "slices"
    out.mkdir(exist_ok=False)
    baselines = [slice_stl(p, out / f"baseline_{i}", profiles, executable) for i, p in enumerate(review["baseline_paths"])]
    candidates = slice_parts(review["parts"], out / "parts", profiles, executable)
    review["slicer_comparison"] = compare(baselines, candidates, review["spec"]["objective"])
    review["slice_records"] = dict(baselines=baselines, candidates=candidates)
    _seal(review, path.parent)
    return review


def _verified_review(path):
    review = json.loads(Path(path).read_text())
    approval = review.pop("approval_id", None)
    if not approval or digest(review) != approval:
        raise ValueError("Review changed; prepare or evaluate it again")
    review["approval_id"] = approval
    for artifact, expected in review["artifacts"].items():
        if not Path(artifact).is_file() or file_hash(artifact) != expected:
            raise ValueError("Preview artifact changed; regenerate the review")
    for source in review["original_inputs"]:
        if not Path(source["path"]).is_file() or file_hash(source["path"]) != source["sha256"]:
            raise ValueError("Source changed since preview; regenerate the review")
    return review


def export_approved(review_path, approval_id, output_dir):
    """Approval is specific to geometry, orientation, measurements and limitations."""
    review = _verified_review(review_path)
    if approval_id != review["approval_id"]:
        raise ValueError("Approve the current review ID before final export")
    if review["envelope_gate"] != "PASS":
        raise ValueError("At least one part exceeds the nominal printer envelope")
    if review["assembly_connectivity_gate"] != "PASS":
        raise ValueError("Some solids have no mating joint; define their interfaces and prepare again")
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for part in review["parts"]:
        destination = out / (part["id"] + ".stl")
        shutil.copyfile(part["print_path"], destination)
        if file_hash(destination) != part["print_sha256"]:
            raise ValueError("Part changed during export; no approved manifest was written")
    write_assembly(review["parts"], out / "assembly.3mf")
    _verified_review(review_path)
    manifest = deepcopy(review)
    manifest["status"] = "APPROVED_EXPORT"
    manifest["assembly_3mf"] = dict(path=str(out / "assembly.3mf"), sha256=file_hash(out / "assembly.3mf"), kind="COLORED_GEOMETRY_ONLY")
    for part in manifest["parts"]:
        part["export_path"] = str(out / (part["id"] + ".stl"))
    _write(out / "assembly_manifest.json", manifest)
    lines = ["# Assembly guide", "", "STLs are in millimetres and oriented for printing. Arrange parts of the same color together in the slicer.",
             "assembly.3mf preserves assembled positions and colors; it is geometry only, without slicer profiles or toolpaths.",
             "Use each inverse_transform in assembly_manifest.json to recover its assembly position.", "",
             "Fit is uncalibrated: print a representative PLA pin/socket coupon before the full set.",
             "Pins provide removable alignment; retention under load has not been verified.", ""]
    for index, joint in enumerate(review["joints"], 1):
        if joint["parameters"]["kind"] == "loose_dowels":
            dowels = ", ".join(feature["dowel_part"] for feature in joint["features"])
            lines.append(f"{index}. Insert {dowels} between the matching sockets of {joint['negative']} and {joint['positive']} along {joint['features'][0]['normal']}.")
        else:
            lines.append(f"{index}. Align {joint['negative']} pins with {joint['positive']} sockets along {joint['features'][0]['normal']}.")
    (out / "ASSEMBLY.md").write_text("\n".join(lines) + "\n")
    return manifest
