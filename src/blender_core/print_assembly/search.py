"""Bounded automatic planar search with intact-model fallback and review gate."""

from copy import deepcopy
import json
from pathlib import Path

from .analysis import checked_mesh, cut_proposals
from .spec import normalize
from .workflow import prepare, _seal, _write


def search(raw, output_dir, *, base_dir=Path.cwd(), profiles=None,
           blender_executable="/Applications/Blender.app/Contents/MacOS/Blender",
           slicer_executable="/Applications/BambuStudio.app/Contents/MacOS/BambuStudio", max_candidates=3):
    """Search one monochrome STL; color boundaries must be supplied explicitly."""
    from .slicing import slice_stl, slice_parts, compare, validate_profiles

    spec = normalize(raw, base_dir)
    if len(spec["sources"]) != 1 or Path(spec["sources"][0]["path"]).suffix.lower() != ".stl" or spec["cuts"] or spec["joints"]:
        raise ValueError("Automatic support search needs one uncut STL source")
    if not spec.get("connector"):
        raise ValueError("Supply connector dimensions and clearance before searching")
    if profiles:
        validate_profiles(profiles, spec)
    if type(max_candidates) is not int or not 1 <= max_candidates <= 6:
        raise ValueError("Search is bounded to 1–6 cut candidates")
    # Validate connector settings with the same contract used by actual cut jobs.
    mesh = checked_mesh(spec["sources"][0]["path"])
    mesh.apply_scale(spec["sources"][0]["scale_to_mm"])
    proposals = cut_proposals(mesh, max_candidates)
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    baseline = prepare(spec, out / "intact", blender_executable=blender_executable)
    baseline_records = []
    if profiles:
        baseline_records = [slice_stl(p, out / f"baseline_slice_{i}", profiles, slicer_executable) for i, p in enumerate(baseline["baseline_paths"])]
    candidates = []
    failures = []
    for index, proposal in enumerate(proposals):
        request = deepcopy(spec)
        request["cuts"] = [dict(source=spec["sources"][0]["id"], origin_mm=proposal["origin_mm"], normal=proposal["normal"])]
        directory = out / f"candidate_{index}"
        try:
            review = prepare(request, directory, blender_executable=blender_executable)
            if profiles:
                slices = slice_parts(review["parts"], directory / "slices", profiles, slicer_executable)
                review["slice_records"] = dict(baselines=baseline_records, candidates=slices)
                review["slicer_comparison"] = compare(baseline_records, slices, spec["objective"])
                _seal(review, directory)
            candidates.append(dict(review_path=str(directory / "review.json"), preview_path=review["preview_path"],
                                   approval_id=review["approval_id"], envelope_gate=review["envelope_gate"],
                                   heuristic_overhang_area_mm2=sum(p["orientation"]["heuristic_overhang_area_mm2"] for p in review["parts"]),
                                   slicer_comparison=review["slicer_comparison"]))
        except (ValueError, RuntimeError) as exc:
            failures.append(dict(candidate=index, reason=str(exc)))
    useful = [c for c in candidates if c["envelope_gate"] == "PASS" and c["slicer_comparison"].get("recommend_split") is True]
    selected = min(useful, key=lambda c: c["slicer_comparison"]["candidate_totals"]["time_s"]) if useful else None
    baseline["search_candidates"] = candidates
    baseline["search_failures"] = failures
    if baseline_records:
        baseline["slice_records"] = dict(baselines=baseline_records)
        baseline["slicer_comparison"] = dict(status="PASS" if all(r["status"] == "PASS" for r in baseline_records) else "BLOCKED",
                                             recommend_split=bool(selected), note="See search_candidates for actual split comparisons")
    _seal(baseline, out / "intact")
    report = dict(status="AWAITING_REVIEW", selected_review_path=selected["review_path"] if selected else str(out / "intact/review.json"),
                  selected_approval_id=selected["approval_id"] if selected else baseline["approval_id"],
                  decision="SPLIT_RECOMMENDED" if selected else "KEEP_INTACT_PENDING_EVIDENCE" if not profiles or any(c["slicer_comparison"]["status"] == "BLOCKED" for c in candidates) else "KEEP_INTACT",
                  candidates=sorted(candidates, key=lambda c: c["heuristic_overhang_area_mm2"]), failures=failures,
                  note="Geometric rankings only propose cuts. A split recommendation requires real slice improvements and still needs user approval.")
    if not selected and baseline["envelope_gate"] != "PASS":
        report["decision"] = "NO_PRINTABLE_PLAN"
    _write(out / "search.json", report)
    return report


def coupon(raw, output_dir, *, base_dir=Path.cwd(), **kwargs):
    """Create a small representative pin/socket pair using the exact production backend."""
    import trimesh

    spec = normalize(raw, base_dir)
    config = spec.get("connector")
    if not config:
        raise ValueError("A connector specification is required")
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=False)
    radius = config["radius_mm"] + config["radial_clearance_mm"] + config["min_wall_mm"]
    width = max(24, radius * 12)
    negative_depth = config["root_mm"] + config["min_wall_mm"] + 2
    positive_depth = config["engagement_mm"] + config["axial_clearance_mm"] + config["min_wall_mm"] + 2
    mesh = trimesh.creation.box(extents=[width, max(16, radius * 6), negative_depth + positive_depth])
    mesh.apply_translation([0, 0, (positive_depth - negative_depth) / 2])
    source = out / "coupon_source.stl"
    mesh.export(source)
    request = dict(sources=[dict(id="coupon", path=str(source))], printer=spec["printer"], connector=config,
                   cuts=[dict(source="coupon", origin_mm=[0, 0, 0], normal=[0, 0, 1])])
    return prepare(request, out / "review", **kwargs)
